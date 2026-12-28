import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "deploy"))
import ui


class Fake:
    def __init__(self):
        self.calls = []

    def one_shot(self, command, stdin=None, mounts=()):
        self.calls.append((command, mounts))
        return json.dumps({"repositories": {}, "tasks": [], "events": []} if command == "overview"
                          else {"decision": "deny", "reason": "unknown_task"})

    def grant(self, *arguments):
        self.calls.append(("grant", arguments))
        return "task-1"

    def change(self, change):
        raise SystemExit("cap: refused: unknown_task")

    def stop(self):
        self.calls.append(("stop",))


GRANT = {"repository_id": 1001, "hours": 1, "metadata_only": True, "requests": 5}


class PageTest(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        self.page = ui.Page(self.fake)
        threading.Thread(target=self.page.serve_forever, daemon=True).start()
        self.addCleanup(self.page.server_close)
        self.addCleanup(self.page.shutdown)

    def call(self, path, body=None, role="operator", headers=None, method="POST"):
        sent = {"Content-Type": "application/json"}
        if role:
            sent["Authorization"] = "Bearer " + self.page.tokens.get(role, role)
        sent.update(headers or {})
        request = urllib.request.Request(f"http://{self.page.host}{path}", method=method, headers=sent,
                                         data=json.dumps(body or {}).encode() if method == "POST" else None)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, response.read().decode(), response.headers
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode(), error.headers

    def test_without_a_token_nothing_is_answered(self):
        for role in (None, "guess"):
            for path in ui.ROUTES:
                self.assertEqual(self.call(path, GRANT, role)[0], 401)
        self.assertEqual(self.fake.calls, [])

    def test_the_viewer_cannot_change_anything(self):
        for path, (_, needed) in ui.ROUTES.items():
            if needed == "operator":
                self.assertEqual(self.call(path, GRANT, "viewer")[0], 403)
        self.assertEqual(self.fake.calls, [])
        self.assertEqual(self.call("/api/overview", role="viewer")[0], 200)

    def test_another_host_origin_or_content_type_is_refused(self):
        for headers, status in (({"Host": "attacker.example"}, 403), ({"Origin": "http://attacker.example"}, 403),
                                ({"Content-Type": "text/plain"}, 415)):
            self.assertEqual(self.call("/api/task", GRANT, headers=headers)[0], status)
        self.assertEqual(self.fake.calls, [])

    def test_the_operator_grants_within_bounds_only(self):
        self.assertEqual(self.call("/api/task", GRANT)[0], 200)
        self.assertEqual(self.fake.calls, [("grant", (1001, 1, ["repo.read_metadata"], 5))])
        for wrong in ({"hours": 25}, {"requests": 0}, {"repository_id": "1001"}, {"metadata_only": "no"}):
            self.assertEqual(self.call("/api/task", dict(GRANT, **wrong))[0], 400)
        self.assertEqual(len(self.fake.calls), 1)

    def test_looking_mounts_volumes_read_only(self):
        self.call("/api/overview", role="viewer")
        self.call("/api/simulate", {"task": "t", "repository_id": 1, "operation": "repo.read_content"}, "viewer")
        self.assertTrue(all(mode == "ro" for _, mounts in self.fake.calls for _, mode in mounts))

    def test_a_refusal_is_reported(self):
        status, body, _ = self.call("/api/revoke", {"task": "t"})
        self.assertEqual((status, "unknown_task" in body), (409, True))

    def test_static_files_have_a_strict_policy_and_nothing_else_is_served(self):
        status, body, headers = self.call("/", method="GET", role=None)
        self.assertEqual(status, 200)
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        self.assertNotIn(self.page.tokens["operator"], body)
        for path in ("/../cap.py", "/ui/app.js", "/api/overview"):
            self.assertEqual(self.call(path, method="GET", role=None)[0], 404)


if __name__ == "__main__":
    unittest.main()
