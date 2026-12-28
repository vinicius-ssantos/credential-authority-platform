#!/usr/bin/env python3
"""A whole instance life with real containers and the emulator: init, use, restart, backup, loss, restore."""
import json
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
sys.path.insert(0, str(ROOT / "deploy"))
import ui  # noqa: E402
from scope import scope  # noqa: E402


def operator_page(name, check, read):
    """The local page against the real instance, over HTTP."""
    page = ui.Page(ui.tool().Instance(name))
    threading.Thread(target=page.serve_forever, daemon=True).start()

    def post(path, body, role="operator"):
        request = urllib.request.Request(f"http://{page.host}{path}", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": "Bearer " + page.tokens[role]})
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    try:
        grant = {"repository_id": 1001, "hours": 1, "metadata_only": False, "requests": 5}
        status, reply = post("/api/task", grant)
        task = reply.get("task", "")
        check("page_creates_a_task_the_agent_can_use", status == 200 and read(task).returncode == 0)
        question = {"task": task, "repository_id": 1001, "operation": "repo.read_content"}
        allowed = post("/api/simulate", question, "viewer")[1]
        other = post("/api/simulate", dict(question, repository_id=1002), "viewer")[1]
        check("page_simulates_the_policy",
              allowed["decision"] == "allow" and other.get("reason") == "repository_not_granted")
        status, seen = post("/api/overview", {}, "viewer")
        mine = [t for t in seen["tasks"] if t["id"] == task]
        check("page_shows_metadata_and_use", status == 200 and mine and mine[0]["used"] == 1
              and "synthetic fixture marker" not in json.dumps(seen))
        check("page_viewer_cannot_revoke", post("/api/revoke", {"task": task}, "viewer")[0] == 403
              and read(task).returncode == 0)
        status, _ = post("/api/revoke", {"task": task})
        done = read(task)
        check("page_revokes", status == 200 and "task_revoked" in done.stdout, done)
        status, _ = post("/api/stop", {})
        check("page_stops_the_instance", status == 200 and read(task).returncode != 0)
    finally:
        page.shutdown()
        page.server_close()


def main():
    name = f"test-{scope()}{uuid.uuid4().hex[:6]}"[:31]
    checks = {}

    def cap(*arguments):
        return subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "--name", name, *arguments],
                              capture_output=True, text=True, timeout=900)

    def check(label, condition, done=None):
        checks[label] = "PASS" if condition else "FAIL"
        detail = "" if condition or done is None else f" rc={done.returncode} {(done.stdout + done.stderr)[-500:]}"
        print(checks[label], label, detail, flush=True)

    with tempfile.TemporaryDirectory() as directory:
        share, other, backup = (str(Path(directory) / n) for n in ("share", "wrong", "backup.tar"))
        try:
            done = cap("init", "--share-file", share)
            check("init_creates_an_instance", done.returncode == 0 and Path(share).is_file(), done)

            def read(task, path="README.md"):
                return cap("read", "--task", task, "--repository-id", "1001", "--path", path)

            done = read("task-none")
            check("nothing_is_granted_at_start", done.returncode == 1 and "unknown_task" in done.stdout, done)
            # Four operations: the read refused by sealed custody is admitted by policy, so it counts too.
            done = cap("grant", "--repository-id", "1001", "--operations", "4")
            task = done.stdout.strip()
            check("owner_grants_a_task", done.returncode == 0 and task.startswith("task-"), done)
            done = read(task)
            check("agent_reads_through_the_broker",
                  done.returncode == 0 and "revoked_confirmed" in done.stdout, done)

            done = cap("stop")
            check("instance_stops", done.returncode == 0 and read(task).returncode != 0, done)
            Path(other).write_text("A" * 43 + "=")
            done = cap("start", "--share-file", other)
            check("wrong_share_does_not_unseal", done.returncode != 0, done)
            done = read(task)
            check("sealed_custody_reads_nothing", done.returncode == 1 and "custody_unavailable" in done.stdout, done)
            done = cap("start", "--share-file", share)
            started = done.returncode == 0
            done = read(task)
            check("policy_and_audit_survive_a_restart", started and done.returncode == 0, done)

            done = cap("backup", backup)
            check("cold_backup", done.returncode == 0 and Path(backup).stat().st_size > 0, done)
            check("share_is_not_in_the_backup", Path(share).read_text().encode() not in Path(backup).read_bytes())
            done = cap("destroy", "--yes")
            check("instance_is_destroyed", done.returncode == 0 and read(task).returncode != 0, done)
            done = cap("restore", backup, "--share-file", share)
            check("restore_from_backup_and_share", done.returncode == 0, done)
            done = read(task)
            check("restored_instance_keeps_the_grant", done.returncode == 0, done)
            done = read(task)
            check("budget_used_before_the_backup_still_counts",
                  done.returncode == 1 and "budget_exhausted" in done.stdout, done)
            done = cap("grant", "--repository-id", "1001")
            second = done.stdout.strip()
            done = cap("revoke", second)
            check("owner_revokes", done.returncode == 0 and "task_revoked" in read(second).stdout, done)
            operator_page(name, check, read)

            # The pilot's own path: an existing RSA key is imported and the App is checked, against the emulator.
            cap("destroy", "--yes")
            key = str(Path(directory) / "app.pem")
            subprocess.run(["openssl", "genrsa", "-traditional", "-out", key, "2048"], check=True,
                           capture_output=True)
            app = ["--github-app", "--rehearsal", "--app-id", "424242", "--installation-id", "7777",
                   "--key-file", key, "--repository", "1001=cap-lab/cap-sandbox-positive",
                   "--repository", "1002=cap-lab/cap-sandbox-negative"]
            refused = str(Path(directory) / "share-refused")
            done = cap("init", "--share-file", refused, *app, "--rehearsal-not-installed", "1002")
            check("app_that_differs_from_the_declaration_is_refused_and_removed",
                  done.returncode != 0 and "differ" in done.stderr and not Path(refused).exists()
                  and cap("start", "--share-file", share).returncode != 0, done)
            pilot_share = str(Path(directory) / "share-pilot")
            done = cap("init", "--share-file", pilot_share, *app)
            check("pilot_path_imports_the_key_and_accepts_the_app", done.returncode == 0, done)
            task = cap("grant", "--repository-id", "1001").stdout.strip()
            done = read(task)
            check("pilot_instance_reads_with_the_imported_key",
                  done.returncode == 0 and "revoked_confirmed" in done.stdout, done)
            check("app_key_is_not_in_any_output", "PRIVATE KEY" not in done.stdout + done.stderr)
        finally:
            cap("destroy", "--yes")
    left = subprocess.run(["docker", "volume", "ls", "--quiet", "--filter", f"name=cap-live-{name}"],
                          capture_output=True, text=True).stdout.split()
    check("nothing_is_left", not left)
    failed = [k for k, v in checks.items() if v != "PASS"]
    print(json.dumps({"status": "FAIL" if failed else "PASS", "passed": len(checks) - len(failed), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
