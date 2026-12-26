import subprocess
import unittest
from unittest import mock

from lab import sweep


class SweepTest(unittest.TestCase):
    def test_only_the_current_scope_is_removed(self):
        present = {"container": ["cap-lab-r1-1-aa-broker", "cap-lab-r2-1-bb-broker", "cap-lab-cc-broker", "other"],
                   "volume": [], "network": ["cap-discover-r1-1-dd"], "image": ["cap-lab-r1-1-aa:local"]}
        removed = []

        def docker(kind, verb, *args):
            if verb == "rm":
                removed.append(args[-1])
                present[kind].remove(args[-1])
            return subprocess.CompletedProcess([], 0, "\n".join(present[kind]), "")
        with mock.patch.object(sweep, "docker", docker), mock.patch("builtins.print"):
            self.assertEqual(sweep.sweep("r1-1-"), [])
        self.assertEqual(sorted(removed), ["cap-discover-r1-1-dd", "cap-lab-r1-1-aa-broker", "cap-lab-r1-1-aa:local"])

    def test_refuses_without_a_scope(self):
        with self.assertRaises(SystemExit):
            sweep.sweep("")
