import unittest

from tools import drift


def task(identifier, operations, repositories, **extra):
    return dict({"id": identifier, "principal": "agent-a", "project": "alpha", "environment": "lab",
                 "operations": operations, "repository_ids": repositories, "expires_at": 2000,
                 "max_operations": 5, "revoked": False}, **extra)


POLICY = {"version": 3, "tasks": [task("t1", ["repo.read_content"], [1]),
                                  task("gone", ["repo.read_metadata"], [2], revoked=True),
                                  task("old", ["repo.read_metadata"], [3], expires_at=1)]}
EXACT = {"permissions": {"contents": "read", "metadata": "read"}, "repository_selection": "selected",
         "repository_ids": [1]}


def compare(observed, entries=()):
    return drift.compare(POLICY, observed, list(entries), 1000)


class DriftTest(unittest.TestCase):
    def test_exact_grant_is_in_sync_and_reports_unused(self):
        result = compare(EXACT)
        self.assertEqual(result["status"], "in_sync")
        self.assertEqual(result["unusedGrants"], [{"task": "t1", "operation": "repo.read_content",
                                                   "repository_id": 1}])
        used = compare(EXACT, [{"event": "accepted", "task": "t1", "operation": "repo.read_content",
                                "repository_id": 1}])
        self.assertEqual(used["unusedGrants"], [])

    def test_excess_and_missing(self):
        result = compare({"permissions": {"contents": "write", "administration": "read"},
                          "repository_selection": "selected", "repository_ids": [2]})
        self.assertEqual(result["status"], "drift")
        self.assertEqual([e["permission"] for e in result["permissions"]["excess"]], ["administration", "contents"])
        self.assertEqual([m["permission"] for m in result["permissions"]["missing"]], ["metadata"])
        self.assertEqual(result["permissions"]["beyondCatalog"], ["administration"])
        self.assertEqual(result["repositories"], {"selection": "selected", "excess": [2], "missing": [1]})

    def test_all_repositories_is_excess(self):
        self.assertEqual(compare(dict(EXACT, repository_selection="all"))["repositories"]["excess"], ["all"])

    def test_unobserved_repositories_are_never_in_sync(self):
        observed = {k: v for k, v in EXACT.items() if k != "repository_ids"}
        result = compare(observed)
        self.assertEqual(result["status"], "incomplete")
        self.assertTrue(result["unsupported"])

    def test_malformed_snapshot_gives_no_comparison(self):
        for bad in ({}, dict(EXACT, permissions={"contents": "owner"}), dict(EXACT, repository_ids=["1"])):
            with self.assertRaises(ValueError):
                compare(bad)
