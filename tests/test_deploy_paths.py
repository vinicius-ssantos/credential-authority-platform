import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Paths(unittest.TestCase):
    def test_share_and_backup_inside_the_repository_are_refused_before_docker(self):
        for command in (["init", "--share-file", "share"], ["backup", str(ROOT / "deploy" / "b.tar")]):
            done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), *command], cwd=ROOT,
                                  capture_output=True, text=True, env={"PATH": ""})
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("outside the repository", done.stderr)
            self.assertFalse((ROOT / "share").exists())

    def test_a_real_app_needs_the_owners_explicit_acceptance(self):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "init", "--share-file",
                               "../x", "--github-app"], cwd=ROOT, capture_output=True, text=True, env={"PATH": ""})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("not authorized", done.stderr)


if __name__ == "__main__":
    unittest.main()
