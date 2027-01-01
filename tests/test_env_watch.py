import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab"))

import add_project  # noqa: E402
import env_watch  # noqa: E402


class EnvWatchTest(unittest.TestCase):
    TEXT = ("\ufeffAPI_KEY=synthetic\r\nexport DB_PASSWORD = 'synthetic'\r\nEMPTY_TOKEN=\r\nPORT=80\r\n"
            "TOKEN_FILE=/run/x\r\nDATABASE_URL=postgres://u:synthetic@db/x\r\nOTHER_SECRET=${FROM_SHELL}\r\n"
            "SESSION_SECRET= # comment\r\nGITHUB_PAT=synthetic\r\n")

    def test_only_names_with_a_secret_value_are_listed(self):
        self.assertEqual(env_watch.secret_names(self.TEXT), ["API_KEY", "DB_PASSWORD", "DATABASE_URL", "GITHUB_PAT"])

    def test_scanning_skips_templates_and_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (".env", ".env.example", "node_modules/.env", "app/.env.dev"):
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_text("API_TOKEN=synthetic\n")
            found = [(str(p.relative_to(root)).replace("\\", "/"), n) for p, n in env_watch.scan(root)]
            self.assertEqual(found, [(".env", ["API_TOKEN"]), ("app/.env.dev", ["API_TOKEN"])])

    def test_emptying_keeps_everything_else(self):
        data = self.TEXT.encode()
        emptied = add_project.blank(data, ["API_KEY", "DB_PASSWORD"])
        self.assertIn(b"\xef\xbb\xbfAPI_KEY=\r\nexport DB_PASSWORD =\r\n", emptied)
        self.assertEqual(emptied.split(b"\r\n")[2:], data.split(b"\r\n")[2:])
