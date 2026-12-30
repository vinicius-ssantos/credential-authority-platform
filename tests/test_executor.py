import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import executor  # noqa: E402

VALUE = "synthetic-value-9f3a"
PROGRAM = "import os,sys; print(os.environ['API_KEY']); sys.exit(0 if os.environ['API_KEY'] == sys.argv[1] else 3)"


class ExecutorTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        (self.base / "cap.json").write_text(json.dumps({"project": "demo", "secrets": ["API_KEY"]}))
        (self.base / "identity.json").write_text("{}")
        self.action = {"task": "t", "manifest": "cap.json", "directory": ".",
                       "command": [sys.executable, "-c", PROGRAM, VALUE]}
        self.config = {"identity": "identity.json", "server": "host:1", "actions": {"web": self.action}}
        self.asked = []

    def fetch(self, *args):
        self.asked.append(args)
        return {"API_KEY": VALUE}

    def perform(self, name="web", fetch=None):
        return executor.perform(self.base, self.config, name, fetch or self.fetch)

    def load(self, config):
        path = self.base / "actions.json"
        path.write_text(json.dumps(config))
        return executor.load(path)

    def test_the_program_gets_the_value_and_the_caller_only_the_status(self):
        self.assertEqual(self.perform(), {"action": "web", "status": "done"})
        self.assertEqual(self.asked, [({}, "host:1", "t", "demo", ["API_KEY"])])

    def test_output_and_values_are_never_returned(self):
        self.action["command"][-1] = "other"
        reply = self.perform()
        self.assertEqual(reply, {"action": "web", "status": "failed", "reason": "exit", "code": 3})
        self.assertNotIn(VALUE, json.dumps(reply))

    def test_an_undeclared_action_fetches_nothing(self):
        self.assertEqual(self.perform("db")["reason"], "unknown_action")
        self.assertEqual(self.asked, [])

    def test_a_refusal_starts_nothing(self):
        def refuse(*_):
            raise LookupError("task_revoked")
        self.assertEqual(self.perform(fetch=refuse), {"action": "web", "status": "refused", "reason": "task_revoked"})

    def test_the_file_must_be_exact(self):
        self.assertEqual(self.load(self.config)[1], self.config)
        for config in (dict(self.config, extra=1), dict(self.config, server="host"),
                       dict(self.config, actions={"web": dict(self.action, shell=True)}),
                       dict(self.config, actions={"web": dict(self.action, command="ls")}),
                       dict(self.config, actions={"../x": self.action})):
            with self.subTest(config=config), self.assertRaises(SystemExit):
                self.load(config)


if __name__ == "__main__":
    unittest.main()
