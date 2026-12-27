import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from deploy.cap import create_private

ROOT = Path(__file__).resolve().parents[1]


class Paths(unittest.TestCase):
    def test_share_and_backup_inside_the_repository_are_refused_before_docker(self):
        for command in (["init", "--share-file", "share"], ["backup", str(ROOT / "deploy" / "b.tar")]):
            done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), *command], cwd=ROOT,
                                  capture_output=True, text=True, env={"PATH": ""})
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("outside the repository", done.stderr)
            self.assertFalse((ROOT / "share").exists())

    def test_no_option_configures_a_real_provider(self):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "init", "--share-file",
                               "../x", "--github-app"], cwd=ROOT, capture_output=True, text=True, env={"PATH": ""})
        self.assertEqual(done.returncode, 2)
        self.assertIn("unrecognized arguments", done.stderr)

    def test_a_private_file_is_owner_only_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "share"
            previous = os.umask(0)
            try:
                with create_private(path) as stream:
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                    stream.write(b"x")
            finally:
                os.umask(previous)
            with self.assertRaises(SystemExit):
                create_private(path)
            self.assertEqual(path.read_bytes(), b"x")


if __name__ == "__main__":
    unittest.main()
