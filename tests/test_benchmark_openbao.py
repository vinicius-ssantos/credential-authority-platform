import contextlib
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from tools import benchmark_openbao as benchmark

IMAGE = "ghcr.io/openbao/openbao@sha256:" + "a" * 64


class CleanupTest(unittest.TestCase):
    def exercise(self, outcomes):
        output = io.StringIO()
        with patch("sys.argv", ["benchmark", "--image", IMAGE]), patch.object(
            benchmark, "run", side_effect=outcomes
        ) as runner, contextlib.redirect_stdout(output):
            self.assertEqual(benchmark.main(), 1)
        calls = [call.args for call in runner.call_args_list]
        name = calls[0][calls[0].index("--name") + 1]
        self.assertEqual(calls[1], ("docker", "rm", "-f", name))
        self.assertIn("name=^/" + name + "$", calls[2])
        self.assertNotIn(name, output.getvalue())
        return json.loads(output.getvalue())

    def test_startup_timeout_still_cleans(self):
        report = self.exercise([
            subprocess.TimeoutExpired("docker", 30),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ])
        self.assertEqual(report["checks"]["cleanup"], "PASS")
        self.assertEqual(report["errorType"], "TimeoutExpired")

    def test_cleanup_exception_still_emits_report(self):
        report = self.exercise([
            subprocess.TimeoutExpired("docker", 30),
            subprocess.TimeoutExpired("docker", 30),
            subprocess.CompletedProcess([], 1, "", "daemon unavailable"),
        ])
        self.assertEqual(report["checks"]["cleanup"], "FAIL")
        self.assertEqual(report["cleanupErrorType"], "TimeoutExpired")

    def test_remaining_container_fails_cleanup(self):
        report = self.exercise([
            subprocess.CompletedProcess([], 1, "", ""),
            subprocess.CompletedProcess([], 1, "", ""),
            subprocess.CompletedProcess([], 0, "still-present", ""),
        ])
        self.assertEqual(report["checks"]["cleanup"], "FAIL")

    def test_listing_timeout_fails_cleanup(self):
        report = self.exercise([
            subprocess.TimeoutExpired("docker", 30),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.TimeoutExpired("docker", 30),
        ])
        self.assertEqual(report["checks"]["cleanup"], "FAIL")


if __name__ == "__main__":
    unittest.main()
