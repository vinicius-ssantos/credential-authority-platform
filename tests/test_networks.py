import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab"))
import run  # noqa: E402


def result(code, stderr=""):
    return subprocess.CompletedProcess((), code, "", stderr)


class Networks(unittest.TestCase):
    def test_exhausted_pools_get_an_explicit_subnet(self):
        replies = [result(1, "all predefined address pools have been fully subnetted"), result(0)]
        with mock.patch.object(run, "docker", side_effect=replies) as docker:
            run.create_network("n", internal=True)
        self.assertIn("--subnet", docker.call_args_list[1].args)
        self.assertIn("--internal", docker.call_args_list[1].args)

    def test_any_other_failure_is_not_retried(self):
        with mock.patch.object(run, "docker", return_value=result(1, "permission denied")) as docker:
            with self.assertRaises(RuntimeError):
                run.create_network("n", internal=False)
        docker.assert_called_once()


if __name__ == "__main__":
    unittest.main()
