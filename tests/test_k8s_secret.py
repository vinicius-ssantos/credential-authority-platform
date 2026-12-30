import base64
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import k8s_secret  # noqa: E402

VALUE = "synthetic-value-41"
ARGS = ["--namespace", "n", "--secret", "s", "--deployment", "d", "--key", "API_KEY", "--kubectl", "sudo -n kubectl"]


class K8sSecretTest(unittest.TestCase):
    def run_with(self, codes, environment):
        calls = []

        def run(command, **kwargs):
            calls.append((command, kwargs.get("input")))
            return SimpleNamespace(returncode=codes[len(calls) - 1])

        with mock.patch.dict("os.environ", environment, clear=True):
            return k8s_secret.main(ARGS, run), calls

    def test_the_value_goes_on_standard_input_only(self):
        code, calls = self.run_with([0, 0, 0], {"API_KEY": VALUE, "OTHER": "x"})
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][0][:3], ["sudo", "-n", "kubectl"])
        self.assertNotIn(VALUE, json.dumps([c for c, _ in calls]))
        self.assertEqual(json.loads(calls[0][1])["data"], {"API_KEY": base64.b64encode(VALUE.encode()).decode()})
        self.assertIn("--server-side", calls[0][0])

    def test_a_failed_step_stops_the_rest(self):
        code, calls = self.run_with([1], {"API_KEY": VALUE})
        self.assertEqual((code, len(calls)), (1, 1))

    def test_a_missing_value_changes_nothing(self):
        with self.assertRaises(SystemExit):
            self.run_with([], {"API_KEY": ""})


if __name__ == "__main__":
    unittest.main()
