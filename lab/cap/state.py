"""SQLite projection of the audit log: consumed assertions and grant outcomes."""
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

from .common import Deny

SCHEMA = """
CREATE TABLE IF NOT EXISTS consumed (issuer TEXT, jti TEXT, task TEXT, PRIMARY KEY (issuer, jti));
CREATE TABLE IF NOT EXISTS grants (id TEXT PRIMARY KEY, principal TEXT, task TEXT, repository_id INTEGER, state TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER);
"""
OPEN_STATES = ("requested", "issued")


def apply(db, entry):
    if entry["event"] == "accepted":
        db.execute("INSERT INTO consumed VALUES (?,?,?)", (entry["issuer"], entry["jti"], entry["task"]))
    elif entry["event"] == "grant":
        db.execute("INSERT INTO grants VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state",
                   (entry["grant_id"], entry["principal"], entry["task"], entry["repository_id"], entry["state"]))
    elif entry["event"] in ("registry", "policy"):
        db.execute("INSERT INTO meta VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (entry["event"] + "_version", entry["version"]))
    db.execute("INSERT INTO meta VALUES ('last_seq',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (entry["seq"],))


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
        with self.lock:
            entries = self.audit.entries()
            if not self.checkpoint_holds(entries):
                raise Deny("quarantine_checkpoint", 503)
            try:
                with closing(self.connect()) as db:
                    row = db.execute("SELECT value FROM meta WHERE key='last_seq'").fetchone()
            except sqlite3.Error:
                raise Deny("state_unavailable", 503) from None
            if (row[0] if row else 0) != len(entries):
                raise Deny("quarantine_state_mismatch", 503)

    def record(self, event):
        """Append and project. Writing while quarantined would let the state catch up, so refuse."""
        with self.lock:
            self.require_current()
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
