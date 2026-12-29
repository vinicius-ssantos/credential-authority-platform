"""The rotation qualification against an emulator: it must fail when the provider does not revoke."""
import contextlib
import io
import json
import secrets
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab"))
import cloudflare_rotation as rotation  # noqa: E402

ACCOUNT = "a" * 32
PARENT = "parent-" + "p" * 30


class Emulator(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, result=None):
        body = json.dumps({"success": status == 200, "result": result, "errors": [{"code": status}]}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        state = self.server.state
        token = self.headers["Authorization"].removeprefix("Bearer ")
        path = self.path.split(f"/accounts/{ACCOUNT}/tokens", 1)[1]
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        parent = token == PARENT
        if path == "/verify":
            known = parent or token in state["values"].values() or token in state["stale"]
            return self.reply(200, {"status": "active"}) if known else self.reply(401)
        if not parent:
            return self.reply(403)
        if path == "/permission_groups":
            return self.reply(200, [{"id": "g1", "name": rotation.CHILD_PERMISSION}])
        if self.command == "GET":
            return self.reply(200, [{"id": i, "name": rotation.PREFIX + i} for i in state["values"]])
        if self.command == "POST":
            identifier = secrets.token_hex(4)
            state["values"][identifier] = "child-" + secrets.token_hex(16)
            state["seen"].append(state["values"][identifier])
            return self.reply(200, {"id": identifier, "value": state["values"][identifier]})
        identifier = path.strip("/").split("/")[0]
        old = state["values"].pop(identifier)
        if state["keeps_old_values"]:
            state["stale"].add(old)
        if self.command == "PUT":
            state["values"][identifier] = "child-" + secrets.token_hex(16)
            state["seen"].append(state["values"][identifier])
            return self.reply(200, state["values"][identifier])
        return self.reply(200, {})

    do_GET = do_POST = do_PUT = do_DELETE = handle_any


class RotationTest(unittest.TestCase):
    def qualify(self, keeps_old_values):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Emulator)
        server.state = {"values": {}, "stale": set(), "seen": [], "keeps_old_values": keeps_old_values}
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rotation.run(f"http://127.0.0.1:{server.server_port}", ACCOUNT, PARENT, patience=0)
        return code, out.getvalue(), server.state

    def test_rotation_and_removal_pass_and_print_no_secret(self):
        code, out, state = self.qualify(keeps_old_values=False)
        self.assertEqual(code, 0, out)
        self.assertEqual(state["values"], {})
        for secret in [PARENT, ACCOUNT, *state["seen"]]:
            self.assertNotIn(secret, out)

    def test_a_provider_that_keeps_the_old_value_fails(self):
        code, out, _ = self.qualify(keeps_old_values=True)
        self.assertEqual(code, 1)
        self.assertIn("FAIL old_value_refused_after_rotation", out)
        self.assertIn("FAIL deleted_token_refused", out)


if __name__ == "__main__":
    unittest.main()
