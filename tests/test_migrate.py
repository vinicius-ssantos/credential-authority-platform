import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import migrate  # noqa: E402

VALUE = "synthetic-value-77\n"
DATA = {"users.acl": base64.b64encode(VALUE.encode()).decode()}
SECRET = {"type": "Opaque", "data": DATA}


class MigrateTest(unittest.TestCase):
    def build(self, directory, copy=SECRET, status="done", source=SECRET):
        (Path(directory) / "actions.json").write_text(json.dumps({"identity": "i", "server": "h:1", "actions": {}}))
        self.calls = []

        def run(command, input=None, **kwargs):
            self.calls.append((command, input))
            if "get" in command:
                out = json.dumps(copy if "cap-s" in command else source)
            else:
                out = "task-1\n"
            return SimpleNamespace(returncode=0, stdout=out)

        return migrate.Migration(directory, "vps", "kubectl", run, lambda *a: {"status": status})

    def test_value_travels_on_standard_input_and_the_action_is_declared(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = self.build(directory)
            self.assertEqual(migration.migrate("n", "s"), 1)
            self.assertNotIn(VALUE.strip(), json.dumps([c for c, _ in self.calls]))
            self.assertIn({"users_acl": VALUE}, [json.loads(i) for _, i in self.calls if i])
            command = migration.actions()["actions"]["n-s"]["command"]
            self.assertIn("users_acl=users.acl", command)
            self.assertNotIn("--deployment", command)
            with self.assertRaisesRegex(migrate.Skip, "already"):
                migration.migrate("n", "s")

    def test_recovery_reads_only_the_copies_and_writes_nothing_to_the_cluster(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = self.build(directory)
            listing = "n/s\nn/cap-s\nmcp/cap-repo-research\nkube-system/cap-x\n"

            def run(command, input=None, **kwargs):
                self.calls.append((command, input))
                out = listing if "secrets" in command else json.dumps(SECRET) if "get" in command else "task-1\n"
                return SimpleNamespace(returncode=0, stdout=out)

            migration.run = run
            migration.perform = lambda *a: self.fail("recovery applies nothing")
            found = migration.copies()
            self.assertEqual(found, [("mcp", "cap-repo-research"), ("n", "cap-s")])
            for namespace, copy in found:
                self.assertEqual(migration.recover(namespace, copy), 1)
            read = [c[c.index("secret") + 1] for c, _ in self.calls if c[:3] == ["kubectl", "get", "secret"]]
            self.assertEqual(read, ["cap-repo-research", "cap-s"])
            self.assertEqual(list(migration.actions()["actions"]), ["n-s"])
            self.assertIn((migration.cap + ["secret", "import-json", "repo-research"],
                           json.dumps({"users_acl": VALUE})), self.calls)
            with self.assertRaisesRegex(migrate.Skip, "already"):
                migration.recover("n", "cap-s")

    def test_two_secrets_with_one_action_name_are_not_confused(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = self.build(directory)
            migration.run = lambda command, input=None, **kwargs: SimpleNamespace(
                returncode=0, stdout=json.dumps(SECRET) if "get" in command else "task-1\n")
            migration.migrate("a-b", "c")
            for call in (lambda: migration.migrate("a", "b-c"),
                         lambda: migration.rotate("a", "b-c", "users.acl", "synthetic-new-88")):
                with self.assertRaisesRegex(migrate.Skip, "taken by a-b/c"):
                    call()

    def test_a_different_copy_revokes_the_grant_and_declares_nothing(self):
        for trouble in ({"copy": {"data": {}}}, {"status": "failed"}):
            with tempfile.TemporaryDirectory() as directory:
                migration = self.build(directory, **trouble)
                with self.assertRaises(migrate.Skip):
                    migration.migrate("n", "s")
                self.assertEqual(self.calls[-1][0][-2:], ["revoke", "task-1"])
                self.assertEqual(migration.actions()["actions"], {})

    def test_what_cannot_be_stored_is_left_alone(self):
        for source in ({"type": "kubernetes.io/tls", "data": DATA},
                       {"type": "Opaque", "data": {"a": base64.b64encode(b"\xff").decode()}}):
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(migrate.Skip):
                    self.build(directory, source=source).migrate("n", "s")
                self.assertEqual(len(self.calls), 1)

    def test_rotation_updates_the_copy_and_restarts_who_names_it(self):
        new = "synthetic-new-88"
        with tempfile.TemporaryDirectory() as directory:
            migration = self.build(directory)
            migration.migrate("n", "s")
            user = {"kind": "Deployment", "metadata": {"namespace": "n", "name": "app"}, "spec": {"template": {"spec": {
                "containers": [], "volumes": [{"secret": {"secretName": "cap-s"}}]}}}}
            stored = {"data": {"users.acl": base64.b64encode(new.encode()).decode()}}

            def run(command, input=None, **kwargs):
                self.calls.append((command, input))
                out = stored if "secret" in command and "get" in command else {"items": [user]}
                return SimpleNamespace(returncode=0, stdout=json.dumps(out))

            migration.run = run
            self.assertEqual(migration.rotate("n", "s", "users.acl", new), ["deployment/app"])
            self.assertNotIn(new, json.dumps([c for c, _ in self.calls]))
            self.assertIn((migration.cap + ["secret", "set", "n-s", "users_acl"], new), self.calls)
            self.assertIn("restart", [part for c, _ in self.calls for part in c])
            with self.assertRaisesRegex(migrate.Skip, "users.acl"):
                migration.rotate("n", "s", "other", new)
            self.calls.clear()
            stored["data"] = {}
            with self.assertRaisesRegex(migrate.Skip, "no service was restarted"):
                migration.rotate("n", "s", "users.acl", new)
            self.assertNotIn("restart", [part for c, _ in self.calls for part in c])

    def test_renewal_replaces_each_grant_and_revokes_the_old_one(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = self.build(directory)
            migration.migrate("n", "s")
            self.calls.clear()

            def run(command, input=None, **kwargs):
                self.calls.append((command, input))
                return SimpleNamespace(returncode=0, stdout="task-2\n")

            migration.run = run
            self.assertEqual(migration.renew(), ["n-s"])
            self.assertEqual(migration.actions()["actions"]["n-s"]["task"], "task-2")
            self.assertEqual(self.calls[-1][0][-2:], ["revoke", "task-1"])

    def test_only_what_workloads_name_outside_system_namespaces(self):
        def workload(namespace, name):
            return {"metadata": {"namespace": namespace}, "spec": {"template": {"spec": {
                "volumes": [{"secret": {"secretName": name}}], "containers": []}}}}
        found = migrate.referenced({"items": [workload("a", "x"), workload("kube-system", "y"), workload("a", "cap-x")]})
        self.assertEqual(found, [("a", "x")])


if __name__ == "__main__":
    unittest.main()
