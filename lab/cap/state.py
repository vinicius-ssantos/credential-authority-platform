"""SQLite projection of the audit log: consumed assertions and grant outcomes."""
import sqlite3
import threading
from contextlib import closing, contextmanager
from pathlib import Path

from .common import Deny

try:
    import fcntl
except ImportError:
    fcntl = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS consumed (issuer TEXT, jti TEXT, task TEXT, PRIMARY KEY (issuer, jti));
CREATE TABLE IF NOT EXISTS grants (id TEXT PRIMARY KEY, principal TEXT, task TEXT, repository_id INTEGER, state TEXT,
    not_after INTEGER);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER);
"""
OPEN_STATES = ("requested", "issued")
# A lease only moves along these edges. Absent states are terminal.
TRANSITIONS = {
    None: {"requested"},
    "requested": {"failed", "unknown", "issued", "revoked_confirmed", "revocation_unconfirmed"},
    "issued": {"unknown", "revoked_confirmed", "revocation_unconfirmed", "delivered"},
    "delivered": {"expired_unconfirmed"},  # A program holds the token; only time ends it.
    "unknown": {"expired_unconfirmed"},
    "revocation_unconfirmed": {"expired_unconfirmed"},
}


def classify(state, not_after, now):
    """What can honestly be said about the provider token behind a lease."""
    if state == "failed":
        return "not_issued"
    if state == "revoked_confirmed":
        return "confirmed_revoked"
    if state == "expired_unconfirmed":
        return "expired_by_time"
    if state in OPEN_STATES:
        return "in_flight"
    if not_after is None:
        return "unbounded"
    return "expirable" if now > not_after else "pending"


@contextmanager
def audit_lock(path, write=False):
    """Broker and operator are separate processes on one chain. Readers work on a read-only mount."""
    if fcntl is None or (not write and not path.exists()):  # No flock on Windows; a missing log fails later.
        yield
        return
    try:
        handle = open(path, "a" if write else "r", encoding="utf-8")
    except OSError:
        raise Deny("audit_unavailable", 503) from None
    with handle:
        fcntl.flock(handle, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield


def apply(db, entry):
    if entry["event"] in ("accepted", "verified"):
        db.execute("INSERT INTO consumed VALUES (?,?,?)", (entry["issuer"], entry["jti"], entry["task"]))
    elif entry["event"] == "grant":
        db.execute("INSERT INTO grants VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state",
                   (entry["grant_id"], entry["principal"], entry["task"], entry["repository_id"], entry["state"],
                    entry.get("not_after")))
        if "not_after" in entry:  # null is meaningful: the provider stated no usable bound.
            db.execute("UPDATE grants SET not_after=? WHERE id=?", (entry["not_after"], entry["grant_id"]))
    elif entry["event"] in ("registry", "policy"):
        db.execute("INSERT INTO meta VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (entry["event"] + "_version", entry["version"]))
    db.execute("INSERT INTO meta VALUES ('last_seq',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (entry["seq"],))
    db.execute("INSERT INTO meta VALUES ('last_hash',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (entry["hash"],))


class State:
    """Missing state is never created implicitly: only bootstrap or reconcile create it."""

    def __init__(self, path, audit, checkpoint_path):
        self.path, self.audit, self.checkpoint_path = Path(path), audit, Path(checkpoint_path)
        self.lock = threading.RLock()

    def connect(self):
        return sqlite3.connect(self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=5)

    def create(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(SCHEMA)

    def checkpoint_holds(self, entries):
        """The audit log must still contain the operator's last observed head."""
        try:
            seq, digest = self.checkpoint_path.read_text(encoding="utf-8").split()
            seq = int(seq)
        except (OSError, ValueError):
            return False
        return seq == 0 or (seq <= len(entries) and entries[seq - 1]["hash"] == digest)

    def require_current(self):
        """Refuse to act on state that is older or newer than the verified audit log."""
        with self.lock, audit_lock(self.audit.path):  # Never see an entry before its projection.
            self._verify_current()

    def _verify_current(self):
        entries = self.audit.entries()
        if not self.checkpoint_holds(entries):
            raise Deny("quarantine_checkpoint", 503)
        try:
            with closing(self.connect()) as db:
                row = db.execute("SELECT value FROM meta WHERE key='last_seq'").fetchone()
                head = db.execute("SELECT value FROM meta WHERE key='last_hash'").fetchone()
        except sqlite3.Error:
            raise Deny("state_unavailable", 503) from None
        if (row[0] if row else 0) != len(entries):
            raise Deny("quarantine_state_mismatch", 503)
        # A rewrite of the same length. State from before this key was kept has none until its next record.
        if head and head[0] != entries[-1]["hash"]:
            raise Deny("quarantine_state_mismatch", 503)

    def record(self, event):
        """Append and project. Writing while quarantined would let the state catch up, so refuse."""
        with self.lock, audit_lock(self.audit.path, write=True):
            self._verify_current()
            if event["event"] == "grant":
                with closing(self.connect()) as db:
                    row = db.execute("SELECT state FROM grants WHERE id=?", (event["grant_id"],)).fetchone()
                if event["state"] not in TRANSITIONS.get(row[0] if row else None, ()):
                    raise Deny("invalid_lease_transition", 500)
            entry = self.audit.append(event)
            try:
                with closing(self.connect()) as db, db:
                    apply(db, entry)
            except sqlite3.Error:
                # The log is now ahead of the projection: every later request quarantines.
                raise Deny("state_unavailable", 503) from None

    def accept_registry(self, version, kind="registry"):
        """Registry and policy only move forward, across restarts and reconciliation."""
        with self.lock:
            self.require_current()
            with closing(self.connect()) as db:
                row = db.execute("SELECT value FROM meta WHERE key=?", (kind + "_version",)).fetchone()
            if row and version < row[0]:
                raise Deny(kind + "_rollback", 503)
            if not row or version > row[0]:
                self.record({"event": kind, "version": version})

    def used(self, task):
        with closing(self.connect()) as db:
            return db.execute("SELECT COUNT(*) FROM consumed WHERE task=?", (task,)).fetchone()[0]

    def seen(self, issuer, jti):
        with closing(self.connect()) as db:
            return db.execute("SELECT 1 FROM consumed WHERE issuer=? AND jti=?", (issuer, jti)).fetchone() is not None

    def open_grants(self):
        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute("SELECT * FROM grants WHERE state IN (?,?)", OPEN_STATES)]

    def leases(self, now):
        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute("SELECT * FROM grants ORDER BY rowid")]
        for row in rows:
            row["outcome"] = classify(row["state"], row["not_after"], now)
        return rows

    def settle(self, now):
        """Close leases whose token can no longer be valid. Time passing is not revocation."""
        with self.lock:
            settled = [r for r in self.leases(now) if r["outcome"] == "expirable"]
            for row in settled:
                self.record({"event": "grant", "grant_id": row["id"], "principal": row["principal"],
                             "task": row["task"], "repository_id": row["repository_id"],
                             "state": "expired_unconfirmed"})
        return len(settled)

    def reconcile(self):
        """Rebuild the projection from the log. Revoked and consumed records cannot be lost."""
        entries = self.audit.entries()
        if not self.checkpoint_holds(entries):
            raise Deny("quarantine_checkpoint", 503)
        self.path.unlink(missing_ok=True)
        self.create()
        with closing(self.connect()) as db, db:
            for entry in entries:
                apply(db, entry)
        return len(entries)
