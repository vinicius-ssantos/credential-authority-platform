"""Offline tests of the lab's audit, state and policy logic. The live lab is lab/run.py."""
from pathlib import Path
import json
import sys
import socket
import threading
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab"))

from cap.audit import AuditLog  # noqa: E402
from cap.common import Deny  # noqa: E402
from cap.issuer import Provider, typed_result  # noqa: E402
from cap.policy import CATALOG, apply_change, authorize, parse_request, used, valid_task, validate  # noqa: E402
from cap.limiter import Limiter  # noqa: E402
from cap.policy import unique_object  # noqa: E402
from cap.state import State, classify  # noqa: E402
from cap import policy, recovery, relay  # noqa: E402

# The broker's handling is tested without its signing libraries, which the CI job of these tests does not install.
_CRYPTO = "cryptography.hazmat.primitives"
with mock.patch.dict(sys.modules, {name: mock.MagicMock() for name in (
        "jwt", "cryptography", "cryptography.hazmat", _CRYPTO, _CRYPTO + ".asymmetric",
        _CRYPTO + ".asymmetric.ed25519")}):
    from cap import broker  # noqa: E402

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

    def test_a_rewritten_chain_of_the_same_length_is_refused(self):
        self.state.record(accepted("a"))
        original = (self.root / "audit").read_text()
        (self.root / "audit").write_text("")
        self.audit.append(accepted("b"))  # A valid chain with another content.
        self.assertEqual(self.reason(self.state.require_current), "quarantine_state_mismatch")
        (self.root / "audit").write_text(original)
        self.state.require_current()

    def test_the_checkpoint_never_blesses_a_rewritten_log(self):
        self.state.record(accepted("a"))
        held = (recovery.AUDIT, recovery.STATE)
        self.addCleanup(lambda: (setattr(recovery, "AUDIT", held[0]), setattr(recovery, "STATE", held[1])))
        recovery.AUDIT, recovery.STATE = self.audit, self.state
        head = self.audit.entries()[-1]["hash"]
        (self.root / "checkpoint").write_text(f"1 {head}")
        (self.root / "audit").write_text("")
        self.audit.append(accepted("b"))
        with mock.patch.object(recovery, "replace") as written:
            self.assertEqual(self.reason(lambda: recovery.main(["checkpoint"])), "quarantine_checkpoint")
        written.assert_not_called()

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


class LeaseTest(StateTest):
    def grant(self, state, **extra):
        self.state.record(dict({"event": "grant", "grant_id": "g", "principal": "a", "task": "t",
                                "repository_id": 1, "state": state}, **extra))

    def test_illegal_transitions_are_refused(self):
        self.grant("requested", not_after=100)
        self.grant("issued", not_after=200)
        self.grant("revoked_confirmed")
        for state in ("issued", "requested", "expired_unconfirmed"):
            with self.assertRaises(Deny) as caught:
                self.grant(state)
            self.assertEqual(caught.exception.reason, "invalid_lease_transition")

    def test_only_an_expired_bound_settles_and_it_is_not_called_revoked(self):
        self.grant("requested", not_after=100)
        self.grant("unknown")
        self.assertEqual(self.state.leases(50)[0]["outcome"], "pending")
        self.assertEqual(self.state.settle(100), 0)
        self.assertEqual(self.state.settle(101), 1)
        self.assertEqual(self.state.leases(101)[0]["outcome"], "expired_by_time")

    def test_unstated_bound_never_expires(self):
        self.grant("requested", not_after=100)
        self.grant("issued", not_after=None)
        self.grant("revocation_unconfirmed")
        self.assertEqual(self.state.settle(10**12), 0)
        self.assertEqual(classify("revocation_unconfirmed", None, 10**12), "unbounded")


class FirewallTest(unittest.TestCase):
    def test_limit_is_per_key_and_slides(self):
        limiter = Limiter()
        self.assertEqual(limiter.admit("a", 1, 0), (True, False))
        self.assertEqual(limiter.admit("a", 1, 1), (False, True))
        self.assertEqual(limiter.admit("a", 1, 2), (False, False))
        self.assertEqual(limiter.admit("b", 1, 2), (True, False))
        self.assertEqual(limiter.admit("a", 1, 60), (True, False))

    def test_duplicate_keys_are_refused(self):
        with self.assertRaises(ValueError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=unique_object)


class FloodAndRevocationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        containment = Path(temp.name) / "containment.json"
        containment.write_text('{"disabled_principals": []}')
        self.state = mock.Mock()
        self.state.require_current.side_effect = Deny("synthetic")
        self.broker = broker.Broker("r", "p", self.state, None, None, containment)

    def test_refusals_are_not_recorded_without_end(self):
        for _ in range(100):
            self.assertEqual(self.broker.handle("t", b"{}", b"peer")[1]["decision"], "deny")
        self.assertEqual(self.state.record.call_count, broker.DENIALS_RECORDED_PER_MINUTE)

    def test_a_task_revoked_after_admission_delivers_nothing(self):
        self.broker.secrets = mock.Mock(**{"read.return_value": "synthetic"})
        rules = {"tasks": [{"id": "t", "revoked": True}]}
        with mock.patch.object(broker.registry, "load_policy", return_value=rules):
            with self.assertRaises(Deny):
                self.broker.deliver("c", "remote", "t", {"project": "p", "names": ["A"]}, {})
        self.state.record.assert_not_called()


class TokenDeliveryTest(unittest.TestCase):
    TASK = {"id": "t", "principal": "a", "project": "p", "environment": "lab", "operations": ["token.issue"],
            "repository_ids": [1], "token_permissions": ["contents:read"], "expires_at": 100, "max_operations": 1,
            "revoked": False}
    REQUEST = {"operation": "token.issue", "repository_id": 1}

    def test_the_task_fixes_the_permissions(self):
        self.assertTrue(policy.valid_task(self.TASK))
        for wrong in (["contents:write"], [], ["contents:read", "administration:read"], "contents:read"):
            with self.subTest(wrong=wrong):
                self.assertFalse(policy.valid_task(dict(self.TASK, token_permissions=wrong)))
        self.assertFalse(policy.valid_task(dict(self.TASK, operations=["repo.read_metadata"])))
        binding = {"subject": "a", "project": "p", "environment": "lab"}
        self.assertEqual(authorize({"tasks": [self.TASK]}, binding, "t", self.REQUEST, 0, 0),
                         {"contents": "read", "metadata": "read"})
        with self.assertRaises(Deny):
            policy.parse_request(dict(self.REQUEST, permissions={"contents": "write"}))

    def make(self, enabled=True, scope=True):
        self.state, provider = mock.Mock(), mock.Mock()
        provider.issue.return_value = (201, {"token": "synthetic-token", "expires_at": "2000-01-01T00:00:00Z",
                                             "permissions": {"contents": "read" if scope else "write"},
                                             "repositories": [{"id": 1}]})
        provider.revoke.return_value = (204, {})
        provider.read.return_value = (401, {})
        made = broker.Broker("r", "p", self.state, mock.Mock(), provider, "c", token_delivery=enabled)
        made.contained = lambda principal: False
        made.require_not_revoked = lambda task: None
        return made, provider

    def issue(self, made):
        return made.issue_token("c", "a", "t", self.REQUEST, {"contents": "read"})

    def states(self):
        return [c.args[0]["state"] for c in self.state.record.call_args_list]

    def test_a_delivery_is_recorded_without_the_token(self):
        made, provider = self.make()
        self.assertEqual(self.issue(made)["result"]["token"], "synthetic-token")
        self.assertEqual(self.states(), ["requested", "issued", "delivered"])
        self.assertNotIn("synthetic-token", str(self.state.record.call_args_list))
        provider.revoke.assert_not_called()

    def test_a_wider_token_is_revoked_and_not_delivered(self):
        made, provider = self.make(scope=False)
        with self.assertRaises(Deny):
            self.issue(made)
        provider.revoke.assert_called()
        self.assertNotIn("delivered", self.states())

    def test_a_token_that_cannot_be_recorded_is_revoked(self):
        made, provider = self.make()

        def record(event):
            if event["state"] == "delivered":
                raise Deny("state_unavailable", 503)

        self.state.record.side_effect = record
        with self.assertRaises(Deny):
            self.issue(made)
        provider.revoke.assert_called()

    def test_an_instance_without_the_option_issues_nothing(self):
        made, provider = self.make(enabled=False)
        with self.assertRaises(Deny):
            self.issue(made)
        provider.issue.assert_not_called()


class RelayDeadlineTest(unittest.TestCase):
    def test_a_connection_is_cut_after_the_total_time(self):
        upstream = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(upstream.close)
        client, served = socket.socketpair()
        self.addCleanup(client.close)
        self.addCleanup(served.close)
        with mock.patch.object(relay, "TARGET", upstream.getsockname()), mock.patch.object(relay, "MAX_SECONDS", 0.2):
            handler = threading.Thread(target=relay.Relay, args=(served, None, None), daemon=True)
            handler.start()
            handler.join(5)
        self.assertFalse(handler.is_alive())


class PolicyAdministrationTest(unittest.TestCase):
    task = {"id": "t1", "principal": "a", "project": "p", "environment": "lab", "operations": ["repo.read_metadata"],
            "repository_ids": [1], "expires_at": 100, "max_operations": 1, "revoked": False}
    bindings = [{"subject": "a", "project": "p", "environment": "lab", "enabled": True}]

    def grant(self, now=50, version=1, **changes):
        task = {k: v for k, v in dict(self.task, **changes).items() if k != "revoked"}
        return apply_change({"version": 1, "tasks": []},
                            {"action": "grant_task", "task": task, "expected_version": version}, self.bindings, now)

    def refused(self, reason, **changes):
        with self.assertRaises(Deny) as caught:
            self.grant(**changes)
        self.assertEqual(caught.exception.reason, reason)

    def test_grant_is_bounded_to_enrolled_identity(self):
        self.assertEqual(self.grant()["version"], 2)
        self.refused("unknown_principal", environment="prod")
        self.refused("invalid_change", now=100)
        self.refused("invalid_change", operations=[])
        self.refused("invalid_change", repository_ids=[True])
        self.refused("stale_version", version=0)

    def test_malformed_document_denies_everything(self):
        for document in ({"version": 1}, {"version": 1, "tasks": [dict(self.task, extra=1)]},
                         {"version": 1, "tasks": [self.task, self.task]}, []):
            with self.assertRaises(Deny) as caught:
                validate(document)
            self.assertEqual(caught.exception.reason, "policy_unavailable")


class VerifyTest(StateTest):
    def task(self, **over):
        return dict({"id": "t", "principal": "p", "project": "a", "environment": "lab",
                     "operations": ["identity.verify"], "repository_ids": [], "expires_at": 100,
                     "max_operations": 0, "revoked": False}, **over)

    def test_needs_a_listing_task_and_no_budget(self):
        binding = {"subject": "p", "project": "a", "environment": "lab"}
        request = parse_request({"operation": "identity.verify"})
        self.assertTrue(valid_task(self.task()))
        self.assertEqual(authorize({"tasks": [self.task()]}, binding, "t", request, 0, 1), {})
        for over, reason in (({"revoked": True}, "task_revoked"), ({"principal": "q"}, "task_not_delegated")):
            self.assertEqual(self.reason(lambda: authorize(
                {"tasks": [self.task(**over)]}, binding, "t", request, 0, 1)), reason)
        self.assertEqual(self.reason(lambda: parse_request(
            {"operation": "identity.verify", "repository_id": 1})), "invalid_request")

    def test_verification_consumes_the_assertion_and_not_the_budget(self):
        self.state.record(dict(accepted("v"), event="verified"))
        self.assertTrue(self.state.seen("i", "v"))
        self.assertEqual(used({"tasks": [self.task()]}, "t", self.audit.entries(), 1), 0)
        self.state.reconcile()
        self.assertTrue(self.state.seen("i", "v"))


class CatalogTest(unittest.TestCase):
    def test_every_operation_is_read_only_and_matches_the_requests_made(self):
        calls = []
        provider = Provider("http://provider", {"installation_id": 1, "repositories": {"1": "o/r"}})
        provider._call = lambda method, path, bearer, body=None, limit=None: calls.append((method, path))
        for name, entry in CATALOG.items():
            self.assertEqual(set(entry["permissions"].values()), {"read"}, name)
            fields = {f: {"path": "README.md", "number": 7}[f] for f in entry["fields"]}
            request = {"operation": name, "repository_id": 1, **fields}
            provider.read("t", request)
        self.assertEqual(calls, [("GET", "/repos/o/r"), ("GET", "/repos/o/r/contents/README.md"),
                                 ("GET", "/repos/o/r/issues?state=open&per_page=20"),
                                 ("GET", "/repos/o/r/issues/7")])


class StandingDelegationTest(unittest.TestCase):
    BINDING = {"subject": "a", "project": "p", "environment": "lab"}
    TASK = {"id": "t", "principal": "a", "project": "p", "environment": "lab", "operations": ["repo.read_metadata"],
            "repository_ids": [1], "expires_at": 10**6, "max_operations": 0, "per_day": 2, "revoked": False}
    REQUEST = {"operation": "repo.read_metadata", "repository_id": 1}

    def test_the_budget_is_the_last_days(self):
        document = {"version": 1, "tasks": [self.TASK]}
        entries = [{"event": "accepted", "task": "t", "ts": ts} for ts in (10, 100_000, 100_001)]
        self.assertEqual(used(document, "t", entries, 100_002), 2)
        self.assertEqual(used(document, "t", entries, 186_401), 0)
        authorize(document, self.BINDING, "t", self.REQUEST, 1, 100_002)
        with self.assertRaises(Deny):
            authorize(document, self.BINDING, "t", self.REQUEST, 2, 100_002)
        total = {"version": 1, "tasks": [{k: v for k, v in self.TASK.items() if k != "per_day"}]}
        self.assertEqual(used(total, "t", entries, 186_401), 3)

    def test_only_a_daily_budget_allows_more_than_a_day(self):
        def grant(task, seconds):
            task = {k: v for k, v in task.items() if k != "revoked"}
            change = {"expected_version": 1, "action": "grant_task", "task": dict(task, expires_at=seconds)}
            bindings = [{"enabled": True, "subject": "a", "project": "p", "environment": "lab"}]
            return apply_change({"version": 1, "tasks": []}, change, bindings, 0)

        plain = dict({k: v for k, v in self.TASK.items() if k != "per_day"}, max_operations=5)
        grant(self.TASK, 90 * 86400)
        for task, seconds in ((self.TASK, 90 * 86400 + 1), (plain, 86401)):
            with self.assertRaises(Deny):
                grant(task, seconds)
        for bad in (dict(self.TASK, per_day=0), dict(self.TASK, per_day=True), dict(self.TASK, max_operations=1)):
            self.assertFalse(valid_task(bad), bad)


class DatabaseTaskTest(unittest.TestCase):
    BINDING = {"subject": "a", "project": "p", "environment": "lab"}
    TASK = {"id": "t", "principal": "a", "project": "p", "environment": "lab", "operations": ["db.list_items"],
            "repository_ids": [], "databases": ["app"], "expires_at": 100, "max_operations": 1, "revoked": False}

    def test_a_task_names_targets_only_for_the_operations_it_has(self):
        self.assertTrue(valid_task(self.TASK))
        repository = {k: v for k, v in self.TASK.items() if k != "databases"}
        repository.update(operations=["repo.read_metadata"], repository_ids=[1])
        self.assertTrue(valid_task(repository))
        for bad in (dict(self.TASK, databases=[]), dict(self.TASK, databases="app"), dict(self.TASK, databases=["*"]),
                    dict(self.TASK, repository_ids=[1]), dict(repository, databases=["app"]),
                    dict(repository, repository_ids=[]), {k: v for k, v in self.TASK.items() if k != "databases"}):
            self.assertFalse(valid_task(bad), bad)

    def test_only_a_named_query_on_a_granted_database(self):
        request = {"operation": "db.list_items", "database": "app"}
        self.assertEqual(authorize({"tasks": [self.TASK]}, self.BINDING, "t", parse_request(request), 0, 0),
                         {"database_role": "reader"})
        with self.assertRaisesRegex(Deny, "database_not_granted"):
            authorize({"tasks": [self.TASK]}, self.BINDING, "t", dict(request, database="other"), 0, 0)
        for extra in ({"sql": "SELECT 1"}, {"repository_id": 1}):
            with self.assertRaisesRegex(Deny, "invalid_request"):
                parse_request(dict(request, **extra))


class SecretTaskTest(unittest.TestCase):
    BINDING = {"subject": "a", "project": "p", "environment": "lab"}
    TASK = {"id": "t", "principal": "a", "project": "p", "environment": "lab", "operations": ["secrets.read"],
            "repository_ids": [], "secrets": ["demo/API_KEY", "demo/DATABASE_URL"], "expires_at": 100,
            "max_operations": 1, "revoked": False}
    REQUEST = {"operation": "secrets.read", "project": "demo", "names": ["API_KEY"]}

    def test_a_task_lists_project_and_name_pairs_and_nothing_wider(self):
        self.assertTrue(valid_task(self.TASK))
        for bad in ([], "demo/API_KEY", ["demo"], ["demo/*"], ["*/API_KEY"], ["demo/PATH"], ["demo/LD_PRELOAD"],
                    ["demo/GIT_SSH_COMMAND"], ["demo/NODE_OPTIONS"], ["demo/a-key"], ["Demo/KEY"]):
            self.assertFalse(valid_task(dict(self.TASK, secrets=bad)), bad)
        self.assertFalse(valid_task({k: v for k, v in self.TASK.items() if k != "secrets"}))
        self.assertFalse(valid_task(dict(self.TASK, repository_ids=[1])))

    def test_one_name_outside_the_task_refuses_the_request(self):
        rules = {"tasks": [self.TASK]}
        self.assertEqual(authorize(rules, self.BINDING, "t", parse_request(dict(self.REQUEST)), 0, 0), {})
        for change in ({"names": ["API_KEY", "OTHER"]}, {"project": "other"}):
            with self.assertRaisesRegex(Deny, "secret_not_granted"):
                authorize(rules, self.BINDING, "t", dict(self.REQUEST, **change), 0, 0)
        for change in ({"names": []}, {"names": "API_KEY"}, {"names": ["API_KEY", "API_KEY"]}, {"names": ["../x"]},
                       {"project": "a/b"}, {"value": "x"}):
            with self.assertRaisesRegex(Deny, "invalid_request"):
                parse_request(dict(self.REQUEST, **change))


class SecretAuditLockTest(unittest.TestCase):
    """The owner's secret changes and the administrator's share one hash chain, so they share one lock."""

    def test_a_secret_change_waits_for_the_administration_lock(self):
        import threading
        from unittest import mock

        from cap import vault
        try:
            import fcntl
        except ImportError:
            self.skipTest("flock is not available")
        with tempfile.TemporaryDirectory() as directory:
            token, audit = Path(directory, "token"), str(Path(directory, "audit.jsonl"))
            token.write_text("writer")
            Path(audit).write_text("")
            with mock.patch.object(vault, "WRITER_TOKEN", str(token)), mock.patch.object(vault, "ADMIN_AUDIT", audit), \
                    mock.patch.object(vault.custody, "call", return_value=(200, {})), mock.patch("builtins.print"):
                writer = threading.Thread(target=vault.manage,
                                          args=("set", {"project": "demo", "name": "KEY", "value": "synthetic"}))
                with open(audit + ".lock", "a") as held:
                    fcntl.flock(held, fcntl.LOCK_EX)
                    writer.start()
                    writer.join(0.5)
                    self.assertTrue(writer.is_alive())
                    self.assertEqual(Path(audit).read_text(), "")
                writer.join(5)
            self.assertEqual([e["event"] for e in AuditLog(audit).entries()], ["secret_change"])


class EnvImportTest(unittest.TestCase):
    """What is read from a .env file is what its program would have read, or nothing."""

    def read(self, text, names):
        from cap import dotenv

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, ".env")
            path.write_bytes(text)
            return dotenv.read(path, names)

    def test_values_are_exactly_those_written(self):
        text = (b"\xef\xbb\xbf# comment\r\nA=plain\r\nexport B = 'single $X # kept'\r\nC=\"two\\nlines \\\"q\\\"\"\n"
                b"Access_Key_ID=abc#def # comment\nD=1\nD=2\nE=a$1b\n")
        self.assertEqual(self.read(text, ["A", "B", "C", "Access_Key_ID", "D", "E"]), {
            "A": "plain", "B": "single $X # kept", "C": 'two\nlines "q"', "Access_Key_ID": "abc#def", "D": "2",
            "E": "a$1b"})

    def test_what_could_be_read_differently_is_refused_without_showing_it(self):
        from cap import dotenv

        for text in (b"A='hidden\nA=second\n'\n", b"B=\"x\nA=hidden\n", b"B='x\nA=hidden\n'\n", b"A=hidden${B}\n", b"A=\"hidden$B\"\n", b"A=hidden$$x\n", b"A='hidden\nrest'\n", b"A=\n", b"B=1\n",
                     b"\xff\xfeA\x00"):
            with self.assertRaises(dotenv.Unreadable, msg=text) as raised:
                self.read(text, ["A"])
            self.assertNotIn("hidden", str(raised.exception))

    def test_a_comment_after_a_blank_is_not_a_value(self):
        from cap import dotenv

        for text in (b"A= # fill in later\n", b"A=\t#x\n", b"A= # isn't set\n"):
            with self.assertRaises(dotenv.Unreadable, msg=text):
                self.read(text, ["A"])
        self.assertEqual(self.read(b"A=#literal\nB=  'q' # c\n", ["A", "B"]), {"A": "#literal", "B": "q"})

    def test_any_line_that_is_not_a_plain_assignment_refuses_the_file(self):
        """Readers disagree about these, and guessing would store a stale or invented value."""
        from cap import dotenv

        for rest in (b"B='x\nA=hidden\n'\n", b"B='let\\'s\nA=hidden\n'\n", b"B='a\\'\n", b"B=\"x\nA=hidden\n\"\n",
                     b"B=\"x\" trailing\n", b"A: hidden\n", b"just words\n", b"export B\n", b"B=1\rA=hidden\n"):
            with self.assertRaises(dotenv.Unreadable, msg=rest) as raised:
                self.read(b"A=real\n" + rest, ["A"])
            self.assertNotIn("hidden", str(raised.exception))
        self.assertEqual(self.read(b"  # c: d\n\n A = real \nC=x\x0cy\nD=\"\\\"\"  # e\n", ["A", "C", "D"]),
                         {"A": "real", "C": "x\x0cy", "D": '"'})

    def test_names_differ_in_more_than_case_and_reserved_ones_stay_refused(self):
        from cap import vault

        for name in ("Token_value", "default", "Secret_Access_Key"):
            self.assertTrue(vault.valid_name(name), name)
        for name in ("Path", "node_options", "ld_preload", "Git_dir", "9A", "A-B"):
            self.assertFalse(vault.valid_name(name), name)
        self.assertFalse(vault.distinct(["Key", "KEY"]))


class ListenAddressTest(unittest.TestCase):
    """The instance is never offered to the public internet or to every interface."""

    def test_only_private_and_loopback_addresses(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("cap_tool", Path(__file__).resolve().parents[1] / "deploy/cap.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        for good in ("127.0.0.1:8443", "10.1.2.3:8443", "192.168.1.9:443", "100.101.102.103:8443", "172.20.0.5:1"):
            self.assertEqual(tool.listen_address(good), good)
        for bad in ("0.0.0.0:8443", "8.8.8.8:8443", "100.128.0.1:8443", "172.32.0.1:8443", "169.254.1.1:8443",
                    "224.0.0.1:8443", "example.com:8443", "[::]:8443", "10.0.0.1", "10.0.0.1:0", "10.0.0.1:65536"):
            with self.assertRaises(SystemExit, msg=bad):
                tool.listen_address(bad)


class RemoteClientScriptTest(unittest.TestCase):
    def test_the_script_starts_as_a_user_runs_it_and_starts_nothing_without_an_identity(self):
        import subprocess

        root = Path(__file__).resolve().parents[1]
        # -I -S: no site packages, as on a runner or computer that has not installed the two libraries.
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory, "cap.json")
            manifest.write_text(json.dumps({"project": "demo", "secrets": ["API_KEY"]}))
            done = subprocess.run(
                [sys.executable, "-B", "-S", str(root / "deploy/cap_remote.py"), "--identity", "absent", "--server",
                 "127.0.0.1:1", "--task", "task-x", "--manifest", str(manifest), "--", sys.executable, "-c",
                 "print('started')"], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 1)
        self.assertIn("cannot read the identity file", done.stderr)
        self.assertNotIn("started", done.stdout)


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
                        {"operation": "repo.read_issue", "repository_id": 1, "number": True},
                        {"operation": "repo.read_issue", "repository_id": 1, "number": 0},
                        {"operation": "repo.read_issue", "repository_id": 1, "number": "1"},
                        {"operation": "repo.list_issues", "repository_id": 1, "number": 1},
                        {"operation": ["x"], "repository_id": 1}, []):
            with self.subTest(request=request), self.assertRaises(Deny):
                parse_request(request)


if __name__ == "__main__":
    unittest.main()
