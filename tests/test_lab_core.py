"""Offline tests of the lab's audit, state and policy logic. The live lab is lab/run.py."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab"))

from cap.audit import AuditLog  # noqa: E402
from cap.common import Deny  # noqa: E402
from cap.issuer import Provider, typed_result  # noqa: E402
from cap.policy import authorize, parse_request  # noqa: E402
from cap.state import State  # noqa: E402

DENIED = {"event": "denied", "reason": "synthetic"}


def accepted(jti):
    return {"event": "accepted", "issuer": "i", "jti": jti, "task": "t"}


class StateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "audit").write_text("")
        (self.root / "checkpoint").write_text("0 -")
        self.audit = AuditLog(self.root / "audit")
        self.state = State(self.root / "db", self.audit, self.root / "checkpoint")
        self.state.create()

    def reason(self, call):
        with self.assertRaises(Deny) as caught:
            call()
        return caught.exception.reason

    def test_recording_while_quarantined_cannot_lift_the_quarantine(self):
        old = (self.root / "db").read_bytes()
        self.state.record(accepted("consumed"))
        (self.root / "db").write_bytes(old)
        for _ in range(3):
            self.assertEqual(self.reason(lambda: self.state.record(DENIED)), "quarantine_state_mismatch")
        self.assertEqual(self.reason(self.state.require_current), "quarantine_state_mismatch")
        self.assertEqual(len(self.audit.entries()), 1)
        self.state.reconcile()
        self.assertTrue(self.state.seen("i", "consumed"))

    def test_truncation_past_checkpoint_blocks_writes_and_reconcile(self):
        self.state.record(accepted("a"))
        head = self.audit.entries()[-1]
        (self.root / "checkpoint").write_text(f"{head['seq']} {head['hash']}")
        (self.root / "audit").write_text("")
        self.assertEqual(self.reason(lambda: self.state.record(DENIED)), "quarantine_checkpoint")
        self.assertEqual(self.reason(self.state.reconcile), "quarantine_checkpoint")
        self.assertEqual((self.root / "audit").read_text(), "")

    def test_edited_entry_and_missing_state_are_refused(self):
        self.state.record(accepted("a"))
        text = (self.root / "audit").read_text()
        (self.root / "audit").write_text(text.replace('"jti": "a"', '"jti": "b"'))
        self.assertEqual(self.reason(self.state.require_current), "audit_unverifiable")
        (self.root / "audit").write_text(text)
        (self.root / "db").unlink()
        self.assertEqual(self.reason(self.state.require_current), "state_unavailable")
        self.assertFalse((self.root / "db").exists())


class RegistryVersionTest(StateTest):
    def test_registry_version_only_moves_forward_even_after_reconcile(self):
        self.state.accept_registry(3)
        self.state.accept_registry(3)
        self.assertEqual(self.reason(lambda: self.state.accept_registry(2)), "registry_rollback")
        self.state.reconcile()
        self.assertEqual(self.reason(lambda: self.state.accept_registry(2)), "registry_rollback")
        self.assertEqual(len(self.audit.entries()), 1)


class TypedResultTest(unittest.TestCase):
    CONTENT = {"type": "file", "encoding": "base64", "sha": "a", "content": "aGk=",
               "download_url": "https://invalid.example/?token=synthetic"}

    def test_undeclared_provider_fields_are_dropped(self):
        result = typed_result({"repository_id": 1, "path": "f"}, self.CONTENT)
        self.assertEqual(result, {"path": "f", "sha": "a", "content": "hi"})

    def test_unexpected_shapes_and_repository_are_refused(self):
        for request, body in (({"repository_id": 1, "path": "f"}, [self.CONTENT]),
                              ({"repository_id": 1, "path": "f"}, dict(self.CONTENT, type="symlink")),
                              ({"repository_id": 1}, {"id": 2, "name": "other", "private": True})):
            with self.subTest(body=body), self.assertRaises(Deny):
                typed_result(request, body)

    def test_repository_names_cannot_reshape_the_url(self):
        for name in ("a/../b", "a/b/c", "a/b?x=1", "https://x/y"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Provider("http://x", {"installation_id": 1, "repositories": {"1": name}})


class PolicyTest(unittest.TestCase):
    BINDING = {"subject": "a", "project": "p", "environment": "lab"}
    TASK = {"id": "t", "principal": "a", "project": "p", "environment": "lab",
            "operations": ["repo.read_metadata"], "repository_ids": [1], "expires_at": 100,
            "max_operations": 1}
    REQUEST = {"operation": "repo.read_metadata", "repository_id": 1}

    def test_default_deny(self):
        self.assertEqual(authorize({"tasks": [self.TASK]}, self.BINDING, "t", self.REQUEST, 0, 0),
                         {"metadata": "read"})
        for tasks, used, now, environment in (([], 0, 0, "lab"), ([self.TASK], 1, 0, "lab"),
                                              ([self.TASK], 0, 100, "lab"), ([self.TASK], 0, 0, "other"),
                                              ([self.TASK, self.TASK], 0, 0, "lab")):
            with self.subTest(tasks=len(tasks), used=used, now=now, environment=environment):
                with self.assertRaises(Deny):
                    authorize({"tasks": tasks}, dict(self.BINDING, environment=environment),
                              "t", self.REQUEST, used, now)

    def test_request_shape_is_exact(self):
        for request in ({"operation": "repo.write", "repository_id": 1},
                        dict(self.REQUEST, repository_id=True), dict(self.REQUEST, extra=1),
                        {"operation": "repo.read_content", "repository_id": 1, "path": "a/../b"},
                        {"operation": "repo.read_content", "repository_id": 1, "path": "/a"},
                        {"operation": ["x"], "repository_id": 1}, []):
            with self.subTest(request=request), self.assertRaises(Deny):
                parse_request(request)


if __name__ == "__main__":
    unittest.main()
