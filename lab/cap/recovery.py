"""Operator actions run outside the broker. Same host and operator: independence is NOT_TESTED."""
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from .audit import AuditLog
from .common import Deny, load_json
from .state import State

AUDIT = AuditLog("/vol/audit/audit.jsonl")
STATE = State("/vol/state/state.sqlite", AUDIT, "/vol/control/checkpoint")
BACKUP = "/vol/operator/state.backup"


def replace(path, text):
    temporary = Path(path + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.chmod(0o600)
    os.replace(temporary, path)


def copy(source, target):
    Path(target).unlink(missing_ok=True)
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)


def main(argv):
    command = argv[0]
    if command == "checkpoint":
        entries = AUDIT.entries()
        replace("/vol/control/checkpoint", f"{len(entries)} {entries[-1]['hash'] if entries else '-'}")
        print(json.dumps({"checkpoint": len(entries)}))
    elif command in ("contain", "release"):
        disabled = set(load_json("/vol/control/containment.json")["disabled_principals"])
        disabled = sorted(disabled | {argv[1]} if command == "contain" else disabled - {argv[1]})
        replace("/vol/control/containment.json", json.dumps({"disabled_principals": disabled}))
        print(json.dumps({"disabled_principals": disabled}))
    elif command == "backup":
        copy("/vol/state/state.sqlite", BACKUP)
        print(json.dumps({"backup": "ok"}))
    elif command == "restore":
        copy(BACKUP, "/vol/state/state.sqlite")
        print(json.dumps({"restore": "ok"}))
    elif command == "reconcile":
        print(json.dumps({"reconciled_entries": STATE.reconcile()}))
    else:
        raise SystemExit("unknown command")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Deny as denial:
        print(json.dumps({"refused": denial.reason}))
        raise SystemExit(1)
