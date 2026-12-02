import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from tools.inventory import scan, inventory, PROJECTS

class InventoryTest(unittest.TestCase):
    def test_synthetic_repository(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def git(*args):
                subprocess.run(["git", "-C", d, *args], check=True, capture_output=True)
            git("init")
            (root / "config.txt").write_text("GITHUB_TOKEN=SYNTHETIC_CANARY_NEVER_EXPORT\nOPENAI_API_KEY=synthetic\n", encoding="utf-8")
            (root / "other.txt").write_text("GITHUB_TOKEN=another-synthetic\n", encoding="utf-8")
            (root / ".env").write_text("TELEGRAM_BOT_TOKEN=synthetic\n", encoding="utf-8")
            (root / "private.pem").write_text("AWS_SECRET_ACCESS_KEY=synthetic\n", encoding="utf-8")
            (root / "nested" / "secrets").mkdir(parents=True)
            (root / "nested" / "secrets" / "fixture.txt").write_text("DATABASE_URL=synthetic\n", encoding="utf-8")
            (root / "nested" / ".env.local").write_text("TELEGRAM_BOT_TOKEN=synthetic\n", encoding="utf-8")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture")
            (root / "untracked.txt").write_text("DATABASE_URL=synthetic\n", encoding="utf-8")
            record = scan(root, "fixture")
            self.assertEqual(record["status"], "scanned")
            self.assertEqual(record["references"]["github"], 2)
            self.assertEqual(record["references"]["ai"], 1)
            self.assertEqual(record["references"]["telegram"], 0)
            self.assertEqual(record["references"]["cloud"], 0)
            self.assertEqual(record["references"]["database"], 0)
            output = json.dumps(record)
            for forbidden in ("SYNTHETIC_CANARY", "config.txt", "other.txt", "GITHUB_TOKEN", str(root)):
                self.assertNotIn(forbidden, output)

    def test_attributes_and_local_config_cannot_change_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def git(*args):
                subprocess.run(["git", "-C", d, *args], check=True, capture_output=True)
            git("init")
            (root / "source.txt").write_text("GITHUB_TOKEN=synthetic\n", encoding="utf-8")
            (root / "binary.dat").write_bytes(b"\x00GITHUB_TOKEN=synthetic")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture")
            before = scan(root, "fixture")
            self.assertEqual(before["status"], "scanned")
            self.assertEqual(before["references"]["github"], 1)
            (root / ".gitattributes").write_text("*.txt binary\n", encoding="utf-8")
            (root / ".git" / "info" / "attributes").write_text("*.txt binary\n", encoding="utf-8")
            custom = root / "custom-attributes"
            custom.write_text("*.txt binary\n", encoding="utf-8")
            git("config", "core.attributesFile", str(custom))
            self.assertEqual(scan(root, "fixture"), before)

    def test_missing_projects_are_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            data = inventory(Path(d), Path(d))
            self.assertEqual(len(data["projects"]), len(PROJECTS))
            self.assertTrue(all(p["status"] == "unavailable" for p in data["projects"]))
            self.assertTrue(data["unknowns"])

    def test_non_repository(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(scan(Path(d), "fixture")["status"], "unavailable")

if __name__ == "__main__":
    unittest.main()
