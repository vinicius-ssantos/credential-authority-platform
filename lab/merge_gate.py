#!/usr/bin/env python3
"""The qualification gate with real containers: the check runs isolated, then git admits or refuses the push."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import gate

ROOT = Path(__file__).resolve().parents[1]
IMAGE = next(line.split()[1] for line in (ROOT / "lab" / "Dockerfile").read_text().splitlines()
             if line.startswith("FROM "))
# The candidate's own script decides the result, and also probes what it can reach while it runs.
ISOLATED = """
import os, socket, sys
def refused(action):
    try:
        action()
    except OSError:
        return True
    return False
ok = (refused(lambda: socket.create_connection(("1.1.1.1", 443), 2))
      and refused(lambda: open("/etc/probe", "w"))
      and os.getuid() == 10001
      and not os.path.exists(sys.argv[1]))
sys.exit(0 if ok else 3)
"""


def command(*arguments, **kwargs):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(arguments, capture_output=True, text=True, env=env, timeout=600, **kwargs)


def must(*arguments):
    done = command(*arguments)
    if done.returncode:
        raise RuntimeError(f"{arguments[:3]}: {done.stderr[-300:]}")
    return done.stdout.strip()


def main():
    checks = {}

    def check(name, condition, observed=""):
        checks[name] = "PASS" if condition else "FAIL"
        print(checks[name], name, "" if condition else f" observed={observed}", flush=True)

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        bare, work, evidence, key, public = (root / n for n in ("bare.git", "work", "evidence", "key", "pub"))
        evidence.mkdir()
        must("openssl", "genpkey", "-algorithm", "ed25519", "-out", str(key))
        must("openssl", "pkey", "-in", str(key), "-pubout", "-out", str(public))
        must("git", "init", "-q", "--bare", "-b", "main", str(bare))
        must("git", "clone", "-q", str(bare), str(work))

        def commit(script):
            (work / "check.py").write_text(script)
            must("git", "-C", str(work), "add", "check.py")
            must("git", "-C", str(work), "commit", "-qm", "change", "--allow-empty")
            return must("git", "-C", str(work), "rev-parse", "HEAD")

        commit("")
        must("git", "-C", str(work), "push", "-q", "origin", "HEAD:main")
        configuration = root / "gate.json"
        configuration.write_text(json.dumps({
            "repository": "lab-repository", "ref": "refs/heads/main", "public_key": str(public),
            "evidence_dir": str(evidence), "image": IMAGE, "check": ["python3", "check.py", str(key)]}))
        hook = bare / "hooks" / "update"
        hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" -B "{ROOT}/tools/gate.py" hook "{configuration}" "$@"\n')
        hook.chmod(0o755)

        def candidate(script):
            head = commit(script)
            must("git", "-C", str(work), "push", "-qf", "origin", "HEAD:candidate")
            return head

        def qualify(head):
            return command(sys.executable, "-B", str(ROOT / "tools" / "gate.py"), "qualify",
                           "--config", str(configuration), "--repository", str(bare), "--head", head,
                           "--key", str(key))

        def push():
            return command("git", "-C", str(work), "push", "origin", "HEAD:main")

        head = candidate("raise SystemExit(1)\n")
        done = qualify(head)
        check("failing_check_is_not_signed",
              done.returncode == 1 and "check_failed" in done.stderr and not list(evidence.iterdir()), done.stderr)
        done = push()
        check("unqualified_push_is_refused", done.returncode != 0 and "unqualified" in done.stderr, done.stderr)

        head = candidate(ISOLATED)
        done = qualify(head)
        check("check_runs_without_network_key_or_writable_root", done.returncode == 0, done.stderr)
        done = push()
        check("qualified_commit_is_merged",
              done.returncode == 0 and must("git", "-C", str(bare), "rev-parse", "main") == head, done.stderr)

    left = command("docker", "ps", "-a", "--format", "{{.Names}}", "--filter", "name=gate-").stdout.split()
    check("no_container_is_left", not left, left)
    failed = [k for k, v in checks.items() if v != "PASS"]
    print(json.dumps({"status": "FAIL" if failed else "PASS", "passed": len(checks) - len(failed), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
