"""Recommend narrower grants per workload from the policy history and the broker audit. Reads; changes nothing.

Tasks live at most a day and ids are never reused, so evidence is gathered per identity (principal, project,
environment) across all its tasks. Only reductions are ever suggested.
"""
import argparse
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.cap.audit import AuditLog
from lab.cap.common import Deny

MIN_TASKS, MIN_DAYS = 3, 30
BUDGET_HEADROOM, BUDGET_SLACK = 2, 4
LIMITATIONS = [
    "Unused is not unneeded: yearly, incident and recovery work may fall outside the observed history.",
    "A workload that misused a permission shows it as used, so it is not suggested for removal.",
    "Use is counted when the broker admits a request, whether or not the provider call then succeeded.",
    "A truncated audit hides use and overstates reductions; compare it with the operator checkpoint first.",
    "Denials do not record the operation asked for, and never justify a suggestion.",
]


def history(admin_entries):
    """Every task ever committed, with the time it first appeared."""
    tasks = {}
    for entry in admin_entries:
        if entry.get("event") == "policy_change":
            for task in entry["policy"]["tasks"]:
                tasks.setdefault(task["id"], (task, entry["ts"]))
    if not tasks:
        raise ValueError("no committed policy")
    return tasks


def recommend(admin_entries, entries, now, min_tasks=MIN_TASKS, min_days=MIN_DAYS):
    tasks = history(admin_entries)
    accepted = [e for e in entries if e.get("event") == "accepted" and e.get("task") in tasks]
    identities = {}
    for task, granted_at in tasks.values():
        key = (task["principal"], task["project"], task["environment"])
        identities.setdefault(key, []).append((task, granted_at))
    suggestions, undecided, rare = [], [], []
    for key, granted in sorted(identities.items()):
        who = dict(zip(("principal", "project", "environment"), key))
        ids = {t["id"] for t, _ in granted}
        uses = [e for e in accepted if e["task"] in ids]

        def evidence(holding):
            since = min(at for _, at in holding)
            facts = {"tasksGranted": len(holding), "daysObserved": int((now - since) // 86400)}
            return facts, len(holding) >= min_tasks and now - since >= min_days * 86400

        for field, used_field, label in (("operations", "operation", "operation"),
                                         ("repository_ids", "repository_id", "repository")):
            for value in sorted({v for t, _ in granted for v in t[field]}):
                facts, enough = evidence([(t, at) for t, at in granted if value in t[field]])
                count = sum(e[used_field] == value for e in uses)
                item = dict(who, **{label: value}, uses=count, **facts)
                if count == 1:
                    rare.append(item)
                elif count == 0:
                    (suggestions if enough else undecided).append(dict(item, suggest=f"stop_granting_{label}"))
        peak = max((sum(e["task"] == i for e in uses) for i in ids), default=0)
        ceiling = max(t["max_operations"] for t, _ in granted)
        if peak and ceiling > BUDGET_SLACK * peak:
            # Only tasks that carried this allowance say anything about needing it.
            facts, enough = evidence([(t, at) for t, at in granted if t["max_operations"] == ceiling])
            item = dict(who, grantedBudget=ceiling, peakUse=peak, suggestedBudget=BUDGET_HEADROOM * peak,
                        suggest="lower_budget", **facts)
            (suggestions if enough else undecided).append(item)
    head = entries[-1]["hash"] if entries else None
    return {"schemaVersion": 1,
            "status": "suggestions" if suggestions else "insufficient_evidence" if undecided else "none",
            "thresholds": {"minTasks": min_tasks, "minDays": min_days},
            "evidence": {"auditEntries": len(entries), "auditHead": head, "identities": len(identities)},
            "suggestions": suggestions, "insufficientEvidence": undecided, "usedOnce": rare,
            "limitations": LIMITATIONS}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--admin-audit", required=True, type=Path, help="committed policy history")
    parser.add_argument("--audit", required=True, type=Path, help="broker audit")
    parser.add_argument("--min-tasks", type=int, default=MIN_TASKS)
    parser.add_argument("--min-days", type=int, default=MIN_DAYS)
    args = parser.parse_args()
    if args.min_tasks < 1 or args.min_days < 0:
        parser.error("thresholds must be at least 1 task and 0 days")
    try:
        result = recommend(AuditLog(args.admin_audit).entries(), AuditLog(args.audit).entries(), time.time(),
                           args.min_tasks, args.min_days)
    except (OSError, ValueError, KeyError, TypeError, Deny) as error:
        print(f"no recommendation: {type(error).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
