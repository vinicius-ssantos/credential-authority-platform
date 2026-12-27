#!/usr/bin/env python3
"""Remove what an interrupted run left behind. Acts only on the CAP_LAB_SCOPE prefix; refuses without one."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.scope import scope

PREFIXES = ("cap-lab-", "cap-discover-", "cap-live-test-")
KINDS = (("container", ("ls", "--all", "--format", "{{.Names}}"), ("rm", "--force", "--volumes")),
         ("volume", ("ls", "--format", "{{.Name}}"), ("rm", "--force")),
         ("network", ("ls", "--format", "{{.Name}}"), ("rm",)),
         ("image", ("ls", "--format", "{{.Repository}}:{{.Tag}}"), ("rm", "--force")))


def docker(*args):
    return subprocess.run(("docker",) + args, capture_output=True, text=True, timeout=120, check=False)


def listed(kind, arguments, mine):
    result = docker(kind, *arguments)
    if result.returncode:
        raise SystemExit(f"cannot list {kind}s")
    return [x for x in result.stdout.split() if x.startswith(mine)]


def sweep(current):
    if not current:
        raise SystemExit("CAP_LAB_SCOPE is required")
    mine = tuple(prefix + current for prefix in PREFIXES)
    left = []
    for kind, listing, removal in KINDS:  # containers first: they hold the rest
        for name in listed(kind, listing, mine):
            docker(kind, *removal, name)
            print(f"swept {kind} {name}")
        left += listed(kind, listing, mine)
    return left


if __name__ == "__main__":
    remaining = sweep(scope())
    if remaining:
        print("not removed:", " ".join(remaining), file=sys.stderr)
    sys.exit(1 if remaining else 0)
