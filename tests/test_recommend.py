import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lab.cap.audit import AuditLog
from tools.recommend import recommend

ROOT = Path(__file__).resolve().parents[1]
DAY = 86400
NOW = 400 * DAY
OPERATIONS = ["repo.read_metadata", "repo.read_content"]


def task(number, operations=OPERATIONS, repositories=(1001,), budget=10, principal="agent-a"):
    return {"id": f"task-{number}", "principal": principal, "project": "alpha", "environment": "lab",
            "operations": list(operations), "repository_ids": list(repositories), "expires_at": NOW + DAY,
            "max_operations": budget, "revoked": False}


def commits(tasks, days_ago=60):
    return [{"event": "policy_change", "ts": NOW - days_ago * DAY, "policy": {"version": 1, "tasks": tasks}}]


def use(number, operation="repo.read_metadata", repository=1001):
    return {"event": "accepted", "task": f"task-{number}", "operation": operation,
            "repository_id": repository, "hash": "h"}


def kinds(result, section="suggestions"):
    return sorted((s["suggest"], s.get("operation") or s.get("repository") or s.get("suggestedBudget"))
                  for s in result[section])


class Recommend(unittest.TestCase):
    def test_unused_operation_and_repository_with_enough_history(self):
        tasks = [task(n, repositories=(1001, 1002), budget=2) for n in range(3)]
        result = recommend(commits(tasks), [use(0), use(1)], NOW)
        self.assertEqual(kinds(result), [("stop_granting_operation", "repo.read_content"),
                                         ("stop_granting_repository", 1002)])

    def test_little_history_suggests_nothing(self):
        for tasks, days in (([task(1), task(2)], 90), ([task(1), task(2), task(3)], 5)):
            result = recommend(commits(tasks, days), [use(1), use(2)], NOW)
            self.assertEqual(result["suggestions"], [])
            self.assertEqual(result["status"], "insufficient_evidence")

    def test_a_rare_operation_is_reported_and_kept(self):
        tasks = [task(n, budget=2) for n in range(3)]
        result = recommend(commits(tasks, 200), [use(0), use(1), use(2, "repo.read_content")], NOW)
        self.assertEqual(result["suggestions"], [])
        self.assertEqual([r["operation"] for r in result["usedOnce"]], ["repo.read_content"])

    def test_recently_added_permission_is_not_judged_by_older_history(self):
        old = [task(n, ["repo.read_metadata"], budget=2) for n in range(3)]
        new = [task(n, budget=2) for n in range(3, 6)]
        history = commits(old, 90) + commits(old + new, 1)
        result = recommend(history, [use(0), use(3)], NOW)
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(kinds(result, "insufficientEvidence"),
                         [("stop_granting_operation", "repo.read_content")])

    def test_budget_is_only_ever_lowered(self):
        tasks = [task(n, ["repo.read_metadata"], budget=100) for n in range(3)]
        result = recommend(commits(tasks), [use(0), use(0), use(0), use(1)], NOW)
        self.assertEqual(kinds(result), [("lower_budget", 6)])

    def test_a_new_larger_budget_is_not_judged_by_older_smaller_ones(self):
        old = [task(n, ["repo.read_metadata"], budget=2) for n in range(3)]
        new = old + [task(3, ["repo.read_metadata"], budget=100)]
        result = recommend(commits(old, 90) + commits(new, 1), [use(0), use(1)], NOW)
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(kinds(result, "insufficientEvidence"), [("lower_budget", 2)])

    def test_another_identity_s_use_does_not_count(self):
        tasks = [task(n, ["repo.read_metadata"], budget=2) for n in range(3)]
        tasks += [task(n, ["repo.read_metadata"], budget=2, principal="agent-b") for n in range(3, 6)]
        result = recommend(commits(tasks), [use(0), use(1)], NOW)
        self.assertEqual({s["principal"] for s in result["suggestions"]}, {"agent-b"})

    def test_never_suggests_anything_beyond_what_was_granted(self):
        source = random.Random(1)
        for _ in range(300):
            tasks = [task(n, source.sample(OPERATIONS, source.randint(1, 2)),
                          source.sample([1001, 1002, 1003], source.randint(1, 3)), source.randint(0, 50))
                     for n in range(source.randint(1, 6))]
            entries = [use(source.randrange(8), source.choice(OPERATIONS + ["repo.write"]),
                           source.choice([1001, 9999])) for _ in range(source.randrange(20))]
            result = recommend(commits(tasks, source.randrange(90)), entries, NOW)
            for item in result["suggestions"] + result["insufficientEvidence"]:
                if item["suggest"] == "lower_budget":
                    self.assertLess(item["suggestedBudget"], item["grantedBudget"])
                elif "operation" in item:
                    self.assertIn(item["operation"], {o for t in tasks for o in t["operations"]})
                else:
                    self.assertIn(item["repository"], {r for t in tasks for r in t["repository_ids"]})

    def test_command_line_verifies_the_chain_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            admin, audit = Path(directory) / "admin.jsonl", Path(directory) / "audit.jsonl"
            admin.write_text("")
            audit.write_text("")
            AuditLog(admin).append({"event": "policy_change", "policy": {"version": 1, "tasks": [task(1)]}})
            command = [sys.executable, str(ROOT / "tools/recommend.py"), "--admin-audit", str(admin),
                       "--audit", str(audit)]
            before = admin.read_bytes()
            done = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual((done.returncode, admin.read_bytes(), audit.read_bytes()), (0, before, b""))
            admin.write_text(admin.read_text().replace("agent-a", "agent-x"))
            done = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
