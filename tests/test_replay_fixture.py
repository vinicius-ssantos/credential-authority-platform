"""Local SQLite uniqueness/durability experiment; never an identity verifier."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest


SCHEMA = """
CREATE TABLE consumed (
    issuer TEXT NOT NULL,
    profile TEXT NOT NULL,
    assertion_id TEXT NOT NULL,
    PRIMARY KEY (issuer, profile, assertion_id)
)
"""
FIXTURE = ("fixture-issuer", "fixture-profile", "fixture-assertion")


def connect_fixture(path, timeout=5):
    # Missing state must not silently become a new replay store.
    return sqlite3.connect(path.resolve().as_uri() + "?mode=rw",
                           uri=True, timeout=timeout)


def record_fixture(path, key, timeout=5):
    """Record a fixed synthetic tuple, not an authorization decision."""
    try:
        with closing(connect_fixture(path, timeout)) as db, db:
            changed = db.execute(
                "INSERT INTO consumed VALUES (?, ?, ?) "
                "ON CONFLICT(issuer, profile, assertion_id) DO NOTHING", key
            ).rowcount
        # Report only after successful commit.
        return "FIXTURE_RECORDED_ONLY" if changed == 1 else "FIXTURE_DUPLICATE"
    except sqlite3.Error:
        return "FIXTURE_UNAVAILABLE"


class ReplayFixtureTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "replay.sqlite"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(SCHEMA)

    def test_concurrent_connections_record_same_tuple_once(self):
        barrier = Barrier(8, timeout=10)

        def worker():
            barrier.wait()
            return record_fixture(self.path, FIXTURE)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: worker(), range(8)))
        self.assertEqual(results.count("FIXTURE_RECORDED_ONLY"), 1)
        self.assertEqual(results.count("FIXTURE_DUPLICATE"), 7)
        with closing(connect_fixture(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM consumed").fetchone(), (1,))

    def test_record_survives_new_python_process(self):
        self.assertEqual(record_fixture(self.path, FIXTURE), "FIXTURE_RECORDED_ONLY")
        code = (
            "import sqlite3,sys;"
            "c=sqlite3.connect(sys.argv[1],uri=True);"
            "r=c.execute('INSERT INTO consumed VALUES (?,?,?) "
            "ON CONFLICT(issuer,profile,assertion_id) DO NOTHING',"
            "('fixture-issuer','fixture-profile','fixture-assertion'));"
            "c.commit();print(r.rowcount);c.close()"
        )
        result = subprocess.run(
            [sys.executable, "-B", "-c", code,
             self.path.resolve().as_uri() + "?mode=rw"],
            check=True, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.stdout.strip(), "0")

    def test_same_assertion_id_in_distinct_fixture_profiles_is_separate(self):
        for key in (FIXTURE, ("fixture-issuer", "fixture-other", FIXTURE[2]),
                    ("fixture-other", "fixture-profile", FIXTURE[2])):
            self.assertEqual(record_fixture(self.path, key), "FIXTURE_RECORDED_ONLY")
            self.assertEqual(record_fixture(self.path, key), "FIXTURE_DUPLICATE")

    def test_missing_store_is_not_created(self):
        self.path.unlink()
        self.assertEqual(record_fixture(self.path, FIXTURE), "FIXTURE_UNAVAILABLE")
        self.assertFalse(self.path.exists())

    def test_locked_store_does_not_report_success(self):
        with closing(connect_fixture(self.path)) as db:
            db.execute("BEGIN EXCLUSIVE")
            try:
                self.assertEqual(record_fixture(self.path, FIXTURE, timeout=0.05),
                                 "FIXTURE_UNAVAILABLE")
            finally:
                db.rollback()
        self.assertEqual(record_fixture(self.path, FIXTURE), "FIXTURE_RECORDED_ONLY")

    def test_corrupt_store_does_not_report_success(self):
        self.path.write_bytes(b"not a sqlite fixture")
        self.assertEqual(record_fixture(self.path, FIXTURE), "FIXTURE_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
