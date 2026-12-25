import argparse
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import discover

DONE = "1:00AM INF 2 commits scanned.\n1:00AM INF no leaks found\n"


class DiscoverTest(unittest.TestCase):
    def test_interpret_accepts_only_complete_scans(self):
        self.assertEqual(discover.interpret(0, "", DONE), (2, {}))
        report = "github-pat\tabc\ta.py\ngithub-pat\tdef\ta.py\n"
        found = discover.interpret(10, report, "1:00AM INF 2 commits scanned.\n1:00AM WRN leaks found: 2\n")
        self.assertEqual(found, (2, {"github-pat": {"files": 1, "commits": 2}}))
        for code, output, log in (
            (0, "", "1:00AM ERR [git] fatal: bad object\n" + DONE),
            (0, "", "1:00AM WRN skipping something\n" + DONE),
            (0, "", "panic: x\n" + DONE),
            (0, "", "1:00AM INF no leaks found\n"),
            (1, "", DONE),
            (10, "", DONE),
            (0, report, DONE),
        ):
            with self.assertRaises(ValueError):
                discover.interpret(code, output, log)

    def test_variable_names_never_carry_values(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*args):
                subprocess.run(["git", "-C", d, *args], check=True, capture_output=True)
            git("init")
            (root / ".env.example").write_text("export API_TOKEN=SECRET_VALUE_A\nHOME=/x\n", encoding="utf-8")
            (root / ".env").write_text("REAL_ENV_NAME=1\n", encoding="utf-8")
            (root / "compose.yml").write_text("a: ${DB_PASSWORD:-SECRET_VALUE_B}\n", encoding="utf-8")
            (root / "a.py").write_text('os.environ.get("SMTP_HOST", "SECRET_VALUE_C")\n', encoding="utf-8")
            git("add", ".")
            git("-c", "user.name=F", "-c", "user.email=f@example.invalid", "commit", "-m", "f")
            with tempfile.TemporaryDirectory() as stage:
                head, _, bare = discover.snapshot(root, Path(stage))
                names = discover.variables(bare, head)
        self.assertEqual([n["name"] for n in names], ["API_TOKEN", "DB_PASSWORD", "SMTP_HOST"])
        self.assertNotIn("SECRET_VALUE", str(names))

    def test_unreadable_refs_are_not_skipped(self):
        for content in ("1" * 40, "garbage"):
            with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as stage:
                def git(*args):
                    subprocess.run(["git", "-C", d, *args], check=True, capture_output=True)
                git("init")
                git("-c", "user.name=F", "-c", "user.email=f@example.invalid", "commit", "--allow-empty", "-m", "f")
                (Path(d) / ".git" / "refs" / "heads" / "bad").write_text(content + "\n", encoding="ascii")
                with self.assertRaises(ValueError):
                    discover.snapshot(Path(d), Path(stage))

    def test_failed_container_removal_is_reported(self):
        failed = subprocess.CompletedProcess([], 1)
        with mock.patch.object(discover, "docker", return_value=failed), mock.patch("sys.stderr"):
            with self.assertRaises(discover.Unsupported):
                discover.remove_container("x")

    def test_repository_argument(self):
        self.assertEqual(discover.repository("a=/b"), ("a", Path("/b")))
        for bad in ("/b", "../a=/b", "a="):
            with self.assertRaises(argparse.ArgumentTypeError):
                discover.repository(bad)
