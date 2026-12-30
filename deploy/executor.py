#!/usr/bin/env python3
"""Run one action the owner declared, with its secrets, and report only whether it worked.

    executor.py --config FILE list
    executor.py --config FILE run NAME

It runs on the service's host, as the owner set it up. Whoever asks for an action passes its name and nothing
else. The program's output is discarded, because it can carry values. Needs PyJWT and cryptography.

The config file, outside any repository:

    {"identity": "identity.json", "server": "ADDRESS:PORT",
     "actions": {"web": {"task": "task-...", "manifest": "cap.json", "directory": "/srv/web",
                         "command": ["docker", "compose", "up", "-d", "--force-recreate", "--wait", "web"]}}}
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
from cap import manifest as manifests  # noqa: E402

NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
FIELDS = {"task", "manifest", "directory", "command"}
TIMEOUT = 600


def load(path):
    """The whole file must be exact: an unknown field or a wrong type refuses every action."""
    path = Path(path).resolve()
    if path.is_relative_to(ROOT):
        raise SystemExit("cap: keep the actions file outside the checkout")
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
        host, _, port = config["server"].rpartition(":")
        valid = (set(config) == {"identity", "server", "actions"} and host and 0 < int(port) < 65536
                 and all(NAME.fullmatch(name) and set(action) == FIELDS
                         and all(isinstance(action[k], str) and action[k] for k in FIELDS - {"command"})
                         and isinstance(action["command"], list) and action["command"]
                         and all(isinstance(part, str) for part in action["command"])
                         for name, action in config["actions"].items()))
        if not valid:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit("cap: the actions file is not valid") from None
    return path.parent, config


def fetch(identity, server, task, project, names):
    from cap import remote  # Needs the two packages, which only a real request does.
    host, _, port = server.rpartition(":")
    try:
        return remote.fetch(identity, host, int(port), task, project, names)
    except remote.Refused as refused:
        raise LookupError(str(refused)) from None


def perform(base, config, name, fetch=fetch):
    """Return the whole answer. Nothing the program printed, and no value, is part of it."""
    def answer(status, **more):
        return {"action": name, "status": status, **more}

    action = config["actions"].get(name)
    if action is None:
        return answer("refused", reason="unknown_action")
    directory = base / action["directory"]
    try:
        project, names = manifests.load(base / action["manifest"])
        identity = json.loads((base / config["identity"]).read_text(encoding="utf-8"))
        if not isinstance(identity, dict) or not directory.is_dir():
            raise ValueError
    except (OSError, ValueError, SystemExit):
        return answer("failed", reason="action_not_ready")
    try:
        values = fetch(identity, config["server"], action["task"], project, names)
    except LookupError as refused:
        return answer("refused", reason=str(refused))
    program = shutil.which(action["command"][0]) or action["command"][0]
    try:
        done = subprocess.run([program, *action["command"][1:]], cwd=directory, env={**os.environ, **values},
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return answer("failed", reason="timeout")
    except (OSError, ValueError):
        return answer("failed", reason="cannot_start")
    return answer("done") if done.returncode == 0 else answer("failed", reason="exit", code=done.returncode)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("run").add_argument("name")
    args = parser.parse_args(argv)
    base, config = load(args.config)
    if args.command == "list":
        print(json.dumps(sorted(config["actions"])))
        return 0
    reply = perform(base, config, args.name)
    print(json.dumps(reply))
    return 0 if reply["status"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
