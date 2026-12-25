"""Seeded leak test of tools/discover.py with the real pinned scanner. Synthetic tokens only, made at run time."""
import json
import random
import string
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import discover

SEEDS = []


def token():
    SEEDS.append("ghp_" + "".join(random.choice(string.ascii_letters + string.digits) for _ in range(36)))
    return SEEDS[-1]


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    *args], check=True, capture_output=True)


def put(root, name, text):
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, encoding="utf-8")


def commit(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-m", message)


def seeded(root):
    git(root, "init", "-b", "main")
    put(root, "removed.py", f't = "{token()}"\n')
    commit(root, "one")
    (root / "removed.py").unlink()
    put(root, "allow.py", f't = "{token()}" # gitleaks:allow\n')
    put(root, ".gitleaks.toml", "[allowlist]\npaths = ['''.*''']\n")
    put(root, ".gitattributes", "*.cfg binary\n*.ini -diff\n")
    put(root, "binary.cfg", f't = "{token()}"\n')
    put(root, "nodiff.ini", f't = "{token()}"\n')
    put(root, ".env.example", "APP_DATABASE_URL=SYNTHETIC_VALUE_NOT_EXPORTED\n")
    put(root, ".github/workflows/ci.yml", "env:\n  A: ${{ secrets.DEPLOY_TOKEN }}\n")
    put(root, "app.js", "const k = process.env.PAYMENT_API_KEY || 'SYNTHETIC_DEFAULT_NOT_EXPORTED'\n")
    commit(root, "two")
    git(root, "checkout", "-b", "side")
    put(root, "side.py", f't = "{token()}"\n')
    commit(root, "side")
    git(root, "checkout", "main")
    git(root, "checkout", "-b", "other")
    put(root, "unmerged.py", f't = "{token()}"\n')
    commit(root, "unmerged")
    git(root, "checkout", "main")
    put(root, "main.py", "x = 1\n")
    commit(root, "main")
    git(root, "merge", "--no-ff", "--no-commit", "side")
    put(root, "merge_only.py", f't = "{token()}"\n')
    commit(root, "merge")


def main():
    failures = []

    def check(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            failures.append(name)

    subprocess.run(["docker", "pull", "-q", discover.IMAGE], check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as tmp:
        leaky, clean = Path(tmp, "leaky"), Path(tmp, "clean")
        for root in (leaky, clean):
            root.mkdir()
        seeded(leaky)
        git(clean, "init", "-b", "main")
        put(clean, "readme.txt", "nothing here\n")
        commit(clean, "clean")
        result = discover.report([("leaky", leaky), ("clean", clean), ("missing", Path(tmp, "missing"))])
        out = json.dumps(result)
        first, second, third = result["repositories"]
        check("every_seeded_leak_counted", first.get("findings", {}).get("github-pat", {}).get("files") == len(SEEDS))
        check("no_seeded_value_in_report", not any(s in out or s[4:20] in out for s in SEEDS))
        check("no_path_message_or_value_in_report",
              not any(x in out for x in ("removed.py", "merge_only", "unmerged", "SYNTHETIC_", str(tmp))))
        check("variable_names_listed", [v["name"] for v in first.get("variables", [])] ==
              ["APP_DATABASE_URL", "DEPLOY_TOKEN", "PAYMENT_API_KEY"])
        check("clean_repository_scanned_with_no_findings", second["status"] == "scanned" and second["findings"] == {})
        check("missing_repository_not_counted_as_clean", third["status"] == "unavailable" and "findings" not in third)
        with tempfile.TemporaryDirectory() as stage:
            head, _, _ = discover.snapshot(leaky, Path(stage))
            code, output, log = discover.run_scanner(Path(stage), ["0" * len(head)])
            try:
                discover.interpret(code, output, log)
                check("unreadable_history_is_an_error", False)
            except ValueError:
                check("unreadable_history_is_an_error", True)
        left = discover.docker("ps", "-aq", "--filter", "name=cap-discover-")
        check("no_scanner_container_left", left.returncode == 0 and not left.stdout.strip())
    print(f"{'FAIL' if failures else 'PASS'}: {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
