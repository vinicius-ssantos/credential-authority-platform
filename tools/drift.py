"""Compare approved policy, observed installation grants and audited usage. Reads files; changes nothing.

The observed snapshot is the provider's installation object (`permissions`, `repository_selection`) with,
optionally, `repository_ids` as listed by the operator.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.cap import policy
from lab.cap.audit import AuditLog
from lab.cap.common import Deny

LEVELS = {"read": 1, "write": 2, "admin": 3}
LIMITATIONS = [
    "The policy file is read as given; the broker, not this tool, checks its authenticity.",
    "The snapshot shows grants at collection time only.",
    "The provider does not report which permissions a token exercised; usage is CAP's own audit.",
]


def parse_observed(observed):
    permissions = observed.get("permissions")
    selection = observed.get("repository_selection")
    repositories = observed.get("repository_ids")
    if (not isinstance(permissions, dict) or selection not in ("all", "selected")
            or not all(re.fullmatch(r"[a-z_]+", str(k)) and v in LEVELS for k, v in permissions.items())
            or not (repositories is None or isinstance(repositories, list)
                    and all(type(r) is int and r > 0 for r in repositories))):
        raise ValueError("observed snapshot is not an installation object")
    return permissions, selection, None if repositories is None else set(repositories)


def compare(document, observed, entries, now):
    policy.validate(document)
    permissions, selection, repositories = parse_observed(observed)
    active = [t for t in document["tasks"] if not t["revoked"] and now < t["expires_at"]]
    needed, needed_repositories = {}, set()
    for task in active:
        needed_repositories.update(task["repository_ids"])
        for operation in (o for o in task["operations"] if o in policy.CATALOG):
            for name, level in policy.CATALOG[operation]["permissions"].items():
                needed[name] = max(needed.get(name, level), level, key=LEVELS.get)
    catalog = {name for entry in policy.CATALOG.values() for name in entry["permissions"]}
    excess = [{"permission": k, "observed": v, "needed": needed.get(k)} for k, v in sorted(permissions.items())
              if LEVELS[v] > LEVELS.get(needed.get(k), 0)]
    missing = [{"permission": k, "needed": v, "observed": permissions.get(k)} for k, v in sorted(needed.items())
               if LEVELS[v] > LEVELS.get(permissions.get(k), 0)]
    unsupported, repository_report = [], {"selection": selection, "excess": [], "missing": []}
    if selection == "all":
        repository_report["excess"] = ["all"]
    elif repositories is None:
        unsupported.append("selected repository list was not supplied; repositories were not compared")
    else:
        repository_report["excess"] = sorted(repositories - needed_repositories)
        repository_report["missing"] = sorted(needed_repositories - repositories)
    used = {(e.get("task"), e.get("operation"), e.get("repository_id")) for e in entries
            if e.get("event") == "accepted"}
    unused = [{"task": t["id"], "operation": o, "repository_id": r} for t in active
              for o in t["operations"] if o in policy.CATALOG for r in t["repository_ids"] if (t["id"], o, r) not in used]
    drift = bool(excess or missing or repository_report["excess"] or repository_report["missing"])
    return {"schemaVersion": 1, "status": "drift" if drift else "incomplete" if unsupported else "in_sync",
            "policyVersion": document["version"], "activeTasks": len(active),
            "permissions": {"excess": excess, "missing": missing,
                            "beyondCatalog": sorted(set(permissions) - catalog)},
            "repositories": repository_report, "unusedGrants": unused,
            "unsupported": unsupported, "limitations": LIMITATIONS}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("policy", "audit", "observed"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.policy.read_text(encoding="utf-8")),
                         json.loads(args.observed.read_text(encoding="utf-8")),
                         AuditLog(args.audit).entries(), time.time())
    except (OSError, ValueError, AttributeError, Deny) as error:
        print(f"no comparison: {type(error).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return {"in_sync": 0, "drift": 1, "incomplete": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
