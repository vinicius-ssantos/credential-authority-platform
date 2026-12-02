"""Disposable SQLite metadata backup experiment, not recovery authorization."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest


SCOPE = "fixture-project/test"
MINIMUM_CHECKPOINT = 2
KINDS = ("grant", "issuer", "identity", "assertion")
DENIED_STATES = {"grant": "revoked", "issuer": "invalidated",
                 "identity": "disabled", "assertion": "consumed"}


def write_fixture(path, checkpoint, rows, scope=SCOPE):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE checkpoint (scope TEXT, generation INTEGER)")
        db.execute("INSERT INTO checkpoint VALUES (?, ?)", (scope, checkpoint))
        db.execute("CREATE TABLE metadata (kind TEXT, id TEXT, status TEXT, PRIMARY KEY(kind,id))")
        db.executemany("INSERT INTO metadata VALUES (?,?,?)", rows)


def backup_fixture(source, destination):
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)


def read_fixture(path):
    # Only existing disposable fixture files; never create an absent evidence DB.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("fixture integrity failure")
        checkpoints = db.execute("SELECT scope,generation FROM checkpoint").fetchall()
        if len(checkpoints) != 1:
            raise ValueError("ambiguous checkpoint")
        rows = db.execute("SELECT kind,id,status FROM metadata ORDER BY kind,id").fetchall()
        return checkpoints[0], rows


def compare_fixture(snapshot, observed_current):
    """Classify local fixture facts only. Never grants use or activates a restore."""
    try:
        (old_scope, old_generation), old_rows = read_fixture(snapshot)
        (current_scope, generation), current_rows = read_fixture(observed_current)
    except (sqlite3.Error, OSError, ValueError):
        return "QUARANTINE_UNAVAILABLE", ()
    if (old_scope != SCOPE or current_scope != SCOPE or type(generation) is not int
            or type(old_generation) is not int or old_generation < 1
            or generation < MINIMUM_CHECKPOINT or generation < old_generation):
        return "QUARANTINE_CHECKPOINT", ()
    expected_ids = {(kind, "fixture-" + kind) for kind in KINDS}
    old = {(kind, ident): status for kind, ident, status in old_rows}
    current = {(kind, ident): status for kind, ident, status in current_rows}
    if (set(old) != expected_ids or set(current) != expected_ids or
            len(old_rows) != len(expected_ids) or len(current_rows) != len(expected_ids)):
        return "QUARANTINE_INCOMPLETE", ()
    for (kind, ident), status in (*old.items(), *current.items()):
        if status not in ("active", DENIED_STATES[kind]):
            return "QUARANTINE_UNKNOWN", ()
    if any(old[k] == DENIED_STATES[k[0]] and current[k] == "active" for k in old):
        return "QUARANTINE_CONFLICT", ()
    denied = tuple(sorted(k[0] for k in old if current[k] == DENIED_STATES[k[0]]))
    # Even matching records remain a model observation, never a resumption result.
    return "FIXTURE_RECONCILED_ONLY", denied


class RecoveryBackupFixtureTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.sqlite"
        self.snapshot = self.root / "snapshot.sqlite"
        self.restored = self.root / "quarantine.sqlite"
        self.current = self.root / "current-observation.sqlite"
        self.active = [(kind, "fixture-" + kind, "active") for kind in KINDS]
        self.denied = [(kind, "fixture-" + kind, DENIED_STATES[kind]) for kind in KINDS]
        write_fixture(self.source, 1, self.active)
        backup_fixture(self.source, self.snapshot)
        # Snapshot is older than committed revocations in the source.
        with closing(sqlite3.connect(self.source)) as db, db:
            db.executemany("UPDATE metadata SET status=? WHERE kind=?",
                           [(status, kind) for kind, _, status in self.denied])
            db.execute("UPDATE checkpoint SET generation=2")
        backup_fixture(self.snapshot, self.restored)

    def test_rec05_real_backup_restore_preserves_old_rows_but_model_denies(self):
        backup_fixture(self.source, self.current)
        self.assertEqual(read_fixture(self.restored), ((SCOPE, 1), sorted(self.active)))
        self.assertEqual(read_fixture(self.current), ((SCOPE, 2), sorted(self.denied)))
        result, denied = compare_fixture(self.restored, self.current)
        self.assertEqual(result, "FIXTURE_RECONCILED_ONLY")
        self.assertEqual(denied, tuple(sorted(KINDS)))
        # Both stores are unchanged by comparison; no live activation exists.
        self.assertEqual(read_fixture(self.restored), ((SCOPE, 1), sorted(self.active)))
        self.assertEqual(read_fixture(self.current), ((SCOPE, 2), sorted(self.denied)))

    def test_rec06_missing_current_evidence_quarantines(self):
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_UNAVAILABLE", ()))
        self.assertFalse(self.current.exists())

    def test_rec06_corrupt_current_fixture_quarantines(self):
        self.current.write_bytes(b"not a sqlite fixture")
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_UNAVAILABLE", ()))

    def test_rec06_incomplete_current_fixture_quarantines(self):
        write_fixture(self.current, 2, self.denied[:-1])
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_INCOMPLETE", ()))

    def test_rec06_unknown_status_quarantines(self):
        rows = self.denied[:-1] + [("assertion", "fixture-assertion", "unknown")]
        write_fixture(self.current, 2, rows)
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_UNKNOWN", ()))

    def test_rec07_stale_checkpoint_quarantines(self):
        backup_fixture(self.snapshot, self.current)
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_CHECKPOINT", ()))

    def test_rec07_conflicting_revocation_quarantines(self):
        self.restored.unlink()
        write_fixture(self.restored, 2, self.denied)
        write_fixture(self.current, 3, self.active)
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_CONFLICT", ()))

    def test_rec10_wrong_scope_quarantines(self):
        write_fixture(self.current, 2, self.denied, scope="fixture-other/test")
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("QUARANTINE_CHECKPOINT", ()))

    def test_positive_model_result_does_not_authorize(self):
        write_fixture(self.current, 2, self.active)
        self.assertEqual(compare_fixture(self.restored, self.current),
                         ("FIXTURE_RECONCILED_ONLY", ()))


if __name__ == "__main__":
    unittest.main()
