import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import door  # noqa: E402

TOKEN = "synthetic-" + "t" * 32


class DoorTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        (base / "cap.json").write_text(json.dumps({"project": "demo", "secrets": ["API_KEY"]}))
        (base / "identity.json").write_text("{}")
        action = {"task": "t", "manifest": "cap.json", "directory": ".",
                  "command": [sys.executable, "-c", "import os; print(os.environ['API_KEY'])"]}
        self.config = base / "actions.json"
        self.config.write_text(json.dumps({"identity": "identity.json", "server": "host:1",
                                           "actions": {"web": action}}))
        self.server = door.Door(("127.0.0.1", 0), self.config, TOKEN)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        fetched = mock.patch.object(door.executor, "perform", self.perform(door.executor.perform))
        fetched.start()
        self.addCleanup(fetched.stop)

    def perform(self, real):
        return lambda base, config, name: real(base, config, name, lambda *_: {"API_KEY": "synthetic-value-77"})

    def post(self, message, token=TOKEN, path="/mcp", **headers):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.server.server_port}{path}", json.dumps(message).encode(),
            {"Authorization": "Bearer " + token, **headers})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def run_action(self, arguments, name="run_action"):
        status, body = self.post({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
        self.assertEqual(status, 200)
        self.assertNotIn("synthetic-value-77", body)
        return json.loads(body)["result"]

    def test_a_declared_action_runs_and_only_its_status_returns(self):
        result = self.run_action({"name": "web"})
        self.assertFalse(result["isError"])
        self.assertEqual(json.loads(result["content"][0]["text"]), {"action": "web", "status": "done"})
        self.assertEqual(self.run_action({}, "list_actions")["content"][0]["text"], '["web"]')

    def test_anything_else_is_an_error(self):
        for arguments, name in (({"name": "db"}, "run_action"), ({"name": "web", "command": ["id"]}, "run_action"),
                                ({"name": 1}, "run_action"), ({}, "grant")):
            self.assertTrue(self.run_action(arguments, name)["isError"], (name, arguments))

    def test_who_is_refused(self):
        message = {"id": 1, "method": "tools/list"}
        self.assertEqual(self.post(message, token="x" * 42)[0], 401)
        self.assertEqual(self.post(message, path="/other")[0], 403)
        self.assertEqual(self.post(message, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.post({"method": "notifications/initialized"})[0], 202)

    def test_stdio_answers_one_line_each(self):
        lines = [json.dumps({"id": 1, "method": "tools/call",
                             "params": {"name": "run_action", "arguments": {"name": "web"}}}),
                 json.dumps({"method": "notifications/initialized"}), "not json", ""]
        out = io.StringIO()
        door.serve_stdio(self.config, io.StringIO("\n".join(lines)), out)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(replies), 2)
        self.assertNotIn("synthetic-value-77", out.getvalue())
        self.assertFalse(replies[0]["result"]["isError"])
        self.assertEqual(replies[1]["error"]["code"], -32700)

    def test_a_line_over_the_limit_is_refused_whole(self):
        lines = io.StringIO("x" * (door.MAX_BODY * 3) + "\n" + json.dumps({"id": 1, "method": "ping"}) + "\n")
        out = io.StringIO()
        door.serve_stdio(self.config, lines, out)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([-32700, None], [r.get("error", {}).get("code") for r in replies])

    def test_a_weak_token_is_refused(self):
        path = self.config.parent / "token"
        path.write_text("short")
        with self.assertRaises(SystemExit):
            door.read_token(path)


if __name__ == "__main__":
    unittest.main()
