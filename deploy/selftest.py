#!/usr/bin/env python3
"""A whole instance life with real containers and the emulator: init, use, restart, backup, loss, restore."""
import hashlib
import json
import secrets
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


def executor_on_another_machine(live, bundle, task, names, check, printed):
    """The executor, with a declared program that succeeds only if it received every value."""
    program = f"import os,sys; print(os.environ); sys.exit(0 if all(n in os.environ for n in {names!r}) else 3)"
    action = {"task": task, "manifest": "cap.json", "directory": ".", "command": ["python", "-c", program]}
    files = {"identity.json": bundle, "cap.json": {"project": "demo", "secrets": names},
             "actions.json": {"identity": "identity.json", "server": "relay:8080", "actions": {"web": action}}}
    # Sent on standard input, not mounted: where Docker runs elsewhere (the CI runner) the checkout is not there.
    start = ("import json,os,pathlib,subprocess,sys\n"
             "spec = json.load(sys.stdin)\n"
             "script = pathlib.Path('/tmp/src/deploy/executor.py')\n"
             "script.parent.mkdir(parents=True)\n"
             "pathlib.Path('/tmp/src/lab').symlink_to('/app')\n"  # As in a checkout, ahead of deploy/cap.py.
             "script.write_text(spec['executor'])\n"
             "for name, body in spec['files'].items():\n"
             "    pathlib.Path('/tmp', name).write_text(json.dumps(body))\n"
             "sys.exit(subprocess.call([sys.executable, '-B', str(script), '--config', '/tmp/actions.json', "
             "'run', 'web'], env=dict(os.environ, PYTHONPATH='/app')))\n")
    spec = {"executor": (ROOT / "deploy" / "executor.py").read_text(encoding="utf-8"), "files": files}
    done = subprocess.run(["docker", "run", "--rm", "--interactive", "--log-driver", "none", "--network",
                           f"{live}-front", f"{live}:local", "python", "-c", start],
                          input=json.dumps(spec), capture_output=True, text=True, timeout=120)
    printed.append(done)
    check("executor_runs_a_declared_action_and_returns_only_the_status",
          done.returncode == 0 and done.stdout.strip() == '{"action": "web", "status": "done"}' and not done.stderr,
          done)
    ask = ("import os,secrets,subprocess,sys,time,urllib.request\n"
           "token = secrets.token_hex(24)\n"
           "open('/tmp/token', 'w').write(token)\n"
           "door = subprocess.Popen([sys.executable, '-B', '/tmp/src/deploy/door.py', '--config', "
           "'/tmp/actions.json', '--token-file', '/tmp/token'], env=dict(os.environ, PYTHONPATH='/app'))\n"
           "body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', "
           "'params': {'name': 'run_action', 'arguments': {'name': 'web'}}}).encode()\n"
           "request = urllib.request.Request('http://127.0.0.1:8600/mcp', body, "
           "{'Authorization': 'Bearer ' + token})\n"
           "for attempt in range(50):\n"
           "    try:\n"
           "        print(urllib.request.urlopen(request, timeout=60).read().decode()); break\n"
           "    except OSError:\n"
           "        time.sleep(0.2)\n"
           "door.kill()\n")
    scripts = {"door.py": (ROOT / "deploy" / "door.py").read_text(encoding="utf-8")}
    done = subprocess.run(["docker", "run", "--rm", "--interactive", "--log-driver", "none", "--network",
                           f"{live}-front", f"{live}:local", "python", "-c",
                           start.split("sys.exit(")[0] + "for name, text in spec['scripts'].items():\n"
                           "    script.with_name(name).write_text(text)\n" + ask],
                          input=json.dumps(dict(spec, scripts=scripts)), capture_output=True, text=True, timeout=180)
    printed.append(done)
    check("an_agent_runs_the_action_through_the_door",
          done.returncode == 0 and '\\"status\\": \\"done\\"' in done.stdout
          and '"isError": false' in done.stdout, done)


def remote_client(name, directory, values, manifest, check, cap, printed):
    """Another machine is a container with no volume of the instance, reaching it only through the relay."""
    live = f"cap-live-{name}"
    refused = cap("remote", "listen", "--address", "0.0.0.0:18443")
    public = cap("remote", "listen", "--address", "8.8.8.8:18443")
    check("public_and_wildcard_addresses_are_refused",
          refused.returncode != 0 and public.returncode != 0 and "private" in public.stderr, public)
    port = 20000 + secrets.randbelow(20000)
    done = cap("remote", "listen", "--address", f"127.0.0.1:{port}")
    printed.append(done)
    published = subprocess.run(["docker", "port", f"{live}-relay"], capture_output=True, text=True).stdout
    check("relay_publishes_only_the_given_address",
          done.returncode == 0 and published.split() == ["8080/tcp", "->", f"127.0.0.1:{port}"], done)
    mounts = subprocess.run(["docker", "inspect", "--format", "{{len .Mounts}}", f"{live}-relay"],
                            capture_output=True, text=True).stdout.strip()
    check("relay_holds_no_volume", mounts == "0")
    identity = Path(directory) / "identity.json"
    done = cap("remote", "export", str(identity))
    printed.append(done)
    check("owner_exports_the_remote_identity", done.returncode == 0 and identity.is_file()
          and "PRIVATE KEY" not in done.stdout + done.stderr, done)
    bundle = json.loads(identity.read_text())
    granted = cap("grant", "--secrets-from", str(manifest), "--remote")
    task = granted.stdout.strip()

    def elsewhere(task_id, identity_bundle=bundle, names=sorted(values)):
        spec = {"bundle": identity_bundle, "host": "relay", "port": 8080, "task": task_id, "project": "demo",
                "names": names}
        done = subprocess.run(["docker", "run", "--rm", "--interactive", "--log-driver", "none", "--network",
                               f"{live}-front", f"{live}:local", "python", "-m", "cap.remote"],
                              input=json.dumps(spec), capture_output=True, text=True, timeout=120)
        printed.append(done)
        try:
            return json.loads(done.stdout)
        except ValueError:
            return {"error": done.stderr[-300:]}

    reply = elsewhere(task)
    check("another_machine_receives_what_its_task_lists",
          reply.get("digests") == {k: hashlib.sha256(v.encode()).hexdigest() for k, v in values.items()})
    local = cap("grant", "--secrets-from", str(manifest)).stdout.strip()
    check("a_local_task_is_not_the_remote_clients", elsewhere(local).get("refused") == "task_not_delegated")
    other = cap("run", "--task", task, "--manifest", str(manifest), "--", sys.executable, "-c", "print(1)")
    check("the_local_agent_cannot_use_the_remote_task", "task_not_delegated" in other.stderr, other)
    forged = dict(bundle, signing_key=subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519"],
                                                     capture_output=True, text=True, check=True).stdout)
    check("a_certificate_without_its_signing_key_is_refused",
          elsewhere(task, forged).get("refused") == "bad_signature")
    executor_on_another_machine(live, bundle, task, sorted(values), check, printed)
    standing = cap("grant", "--secrets-from", str(manifest), "--remote", "--days", "30", "--per-day", "2")
    standing = standing.stdout.strip()
    first, second, third = (elsewhere(standing) for _ in range(3))
    check("a_standing_delegation_is_bounded_per_day",
          "digests" in first and "digests" in second and third.get("refused") == "budget_exhausted", third)
    done = cap("grant", "--secrets-from", str(manifest), "--days", "91", "--per-day", "2")
    check("a_delegation_longer_than_90_days_is_refused", done.returncode != 0 and "invalid_change" in done.stderr,
          done)
    done = cap("remote", "disable")
    check("a_disabled_remote_identity_is_refused",
          done.returncode == 0 and elsewhere(task).get("refused") == "principal_contained", done)
    done = cap("remote", "enable")
    check("an_enabled_remote_identity_works_again", done.returncode == 0 and "digests" in elsewhere(task), done)
    cap("revoke", task)
    check("revoked_remote_task_receives_nothing", elsewhere(task).get("refused") == "task_revoked")
    done = cap("remote", "close")
    check("closing_removes_the_way_in", done.returncode == 0 and not subprocess.run(
        ["docker", "ps", "--all", "--quiet", "--filter", f"name={live}-relay"], capture_output=True,
        text=True).stdout.strip(), done)


def imported_from_a_file(directory, check, cap, printed):
    """The largest a task may list, with the mixed case real projects use, read from a .env file."""
    names = ["Access_Key_ID", "default"] + [f"VALUE_{i:02d}" for i in range(62)]
    values = {n: f"synthetic-{n}-" + secrets.token_hex(8) for n in names}
    source = Path(directory) / "project.env"
    source.write_text("NOT_LISTED=synthetic-unlisted\n" + "".join(f"{n}={v}\n" for n, v in values.items()))
    before = source.read_bytes()
    manifest = Path(directory) / "many.json"
    manifest.write_text(json.dumps({"project": "many", "secrets": names}))
    done = cap("secret", "import", "--manifest", str(manifest), "--from", str(source))
    printed.append(done)
    check("listed_names_are_imported_and_no_value_is_shown",
          done.returncode == 0 and "stored 64" in done.stdout and not any(v in done.stdout + done.stderr
                                                                         for v in values.values()), done)
    check("the_file_is_left_as_it_was", source.read_bytes() == before)
    listed = cap("secret", "list", "many")
    check("only_listed_names_are_stored", listed.stdout.split() == sorted(names), listed)
    task = cap("grant", "--secrets-from", str(manifest)).stdout.strip()
    probe = ("import hashlib,os,json,sys;print(hashlib.sha256(''.join(os.environ[n] for n in json.load(open("
             "sys.argv[1]))['secrets']).encode()).hexdigest())")
    done = cap("run", "--task", task, "--manifest", str(manifest), "--", sys.executable, "-c", probe, str(manifest))
    check("all_of_them_are_delivered_at_once",
          done.stdout.strip() == hashlib.sha256("".join(values[n] for n in names).encode()).hexdigest(), done)
    manifest.write_text(json.dumps({"project": "partial", "secrets": ["VALUE_00", "ABSENT"]}))
    done = cap("secret", "import", "--manifest", str(manifest), "--from", str(source))
    listed = cap("secret", "list", "partial")
    check("a_missing_name_stores_nothing", done.returncode == 1 and "ABSENT" in done.stderr
          and not listed.stdout.split(), done)
    # The largest reply there can be: each byte of this value takes six in JSON.
    largest = names[:64]
    source.write_text("".join(f"{n}={chr(1) * 4096}\n" for n in largest))
    manifest.write_text(json.dumps({"project": "large", "secrets": largest}))
    cap("secret", "import", "--manifest", str(manifest), "--from", str(source))
    task = cap("grant", "--secrets-from", str(manifest)).stdout.strip()
    done = cap("run", "--task", task, "--manifest", str(manifest), "--", sys.executable, "-c",
               "import os;print(len(os.environ['default']))")
    check("the_largest_possible_delivery_arrives", done.stdout.strip() == "4096", done)
    source.unlink()


def new_project(name, directory, share, check, cap, printed):
    """A project is moved into CAP: emptied only when its containers receive the same variables."""
    gpg = Path(directory) / "gpg"  # Stands for gpg, which asks for its passphrase on a terminal.
    gpg.write_text(f"#!{sys.executable}\nimport shutil,sys\na=sys.argv\nshutil.copy(a[-1],a[a.index('-o')+1])\n")
    gpg.chmod(0o700)
    value = "synthetic-" + secrets.token_hex(16)
    for label, wiring in (("interpolated", "    environment: {APP_TOKEN: \"${APP_TOKEN}\"}\n"),
                          ("env_file", "    env_file: .env\n")):
        folder = Path(directory) / f"added-{label.replace('_', '-')}-{name}"
        folder.mkdir()
        (folder / "compose.yaml").write_text(
            f"services:\n  app:\n    image: cap-live-{name}:local\n"
            f"    command: [python, -c, 'import time; time.sleep(600)']\n{wiring}")
        before = f"APP_TOKEN={value}\nPORT=80\n"
        (folder / ".env").write_text(before)
        subprocess.run(["docker", "compose", "up", "-d"], cwd=folder, capture_output=True, timeout=300)
        # No terminal, so that the share is read from standard input.
        done = subprocess.run(
            [sys.executable, "-B", str(ROOT / "deploy" / "add_project.py"), str(folder), "--name", name, "--local",
             directory, "--backups", str(Path(directory) / "copies"), "--gpg", str(gpg), "--runner-pattern", "^$"],
            input=f"y\n{Path(share).read_text()}\n", capture_output=True, text=True, timeout=900,
            start_new_session=True)
        printed.append(done)
        left = (folder / ".env").read_text()
        received = subprocess.run(["docker", "compose", "exec", "-T", "app", "python", "-c",
                                   "import os;print(len(os.environ.get('APP_TOKEN','')))"],
                                  cwd=folder, capture_output=True, text=True, timeout=300).stdout.strip()
        subprocess.run(["docker", "compose", "down", "--timeout", "1"], cwd=folder, capture_output=True, timeout=300)
        if label == "interpolated":
            check("an_added_project_runs_from_cap_with_its_file_emptied",
                  done.returncode == 0 and left == "APP_TOKEN=\nPORT=80\n" and received == str(len(value)), done)
        else:
            check("a_project_that_reads_the_file_itself_gets_it_back",
                  done.returncode == 1 and left == before and received == str(len(value)), done)
    cap("start", "--share-file", share)


def secret_delivery(name, directory, share, check):
    """Synthetic values only: the owner stores them, a granted program receives them, nothing else does."""
    tool = [sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "--name", name]

    def cap(*arguments, stdin=None):
        return subprocess.run([*tool, *arguments], input=stdin, capture_output=True, text=True, timeout=900)

    cap("start", "--share-file", share)  # The page's own test leaves the instance stopped.
    values = {"DATABASE_URL": "postgres://synthetic:" + secrets.token_hex(12) + "@db/app",
              "API_KEY": "synthetic-" + secrets.token_hex(16)}
    printed = []
    for variable, value in values.items():
        done = cap("secret", "set", "demo", variable, stdin=value + "\n")
        printed.append(done)
    check("owner_stores_secrets", all(d.returncode == 0 for d in printed), printed[-1])
    listed = cap("secret", "list", "demo")
    printed.append(listed)
    check("names_are_listed", listed.stdout.split() == sorted(values), listed)
    imported_from_a_file(directory, check, cap, printed)
    manifest = Path(directory) / "cap.json"
    manifest.write_text(json.dumps({"project": "demo", "secrets": sorted(values)}))
    granted = cap("grant", "--secrets-from", str(manifest), "--operations", "3")
    task = granted.stdout.strip()
    printed.append(granted)
    check("owner_grants_delivery", granted.returncode == 0 and task.startswith("task-"), granted)
    # The program proves what it received without printing it.
    probe = ("import hashlib,os,sys;print(hashlib.sha256((os.environ['API_KEY']+os.environ['DATABASE_URL'])"
             ".encode()).hexdigest());sys.exit(7)")
    expected = hashlib.sha256((values["API_KEY"] + values["DATABASE_URL"]).encode()).hexdigest()

    def run(task_id, file=manifest):
        done = cap("run", "--task", task_id, "--manifest", str(file), "--", sys.executable, "-c", probe)
        printed.append(done)
        return done

    done = run(task)
    check("program_receives_its_secrets_and_keeps_its_exit_code",
          done.returncode == 7 and done.stdout.strip() == expected, done)
    wider = Path(directory) / "wider.json"
    wider.write_text(json.dumps({"project": "demo", "secrets": ["API_KEY", "DATABASE_URL", "OTHER_KEY"]}))
    done = run(task, wider)
    check("a_name_outside_the_grant_refuses_everything",
          done.returncode == 1 and "secret_not_granted" in done.stderr and expected not in done.stdout, done)
    wider.write_text(json.dumps({"project": "other", "secrets": ["API_KEY", "DATABASE_URL"]}))
    done = run(task, wider)
    check("another_project_is_refused", "secret_not_granted" in done.stderr, done)
    cap("secret", "delete", "demo", "API_KEY")
    done = run(task)
    check("a_deleted_secret_is_not_delivered", "secret_not_found" in done.stderr and not done.stdout, done)
    cap("secret", "set", "demo", "API_KEY", stdin=values["API_KEY"] + "\n")
    backup = str(Path(directory) / "secrets.tar")
    cap("backup", backup)
    cap("destroy", "--yes")
    cap("restore", backup, "--share-file", share, "--keep-grants")
    granted = cap("grant", "--secrets-from", str(manifest))
    task = granted.stdout.strip()
    done = run(task)
    check("secrets_survive_backup_and_restore", done.stdout.strip() == expected, done)
    cap("revoke", task)
    done = run(task)
    check("revoked_task_receives_nothing", "task_revoked" in done.stderr and not done.stdout, done)
    new_project(name, directory, share, check, cap, printed)
    remote_client(name, directory, values, manifest, check, cap, printed)
    logs = subprocess.run(["docker", "logs", f"cap-live-{name}-broker"], capture_output=True, text=True)
    audit = subprocess.run(["docker", "exec", f"cap-live-{name}-broker", "python", "-c",
                            "print(open('/vol/audit/audit.jsonl').read()+open('/vol/admin/audit.jsonl').read())"],
                           capture_output=True, text=True).stdout
    seen = logs.stdout + logs.stderr + audit + "".join(d.stdout + d.stderr for d in printed)
    check("audit_records_names", '"delivery"' in audit and "secret_change" in audit and "DATABASE_URL" in audit)
    check("no_value_in_logs_audit_or_tool_output", not any(v in seen for v in values.values()))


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
            check("restore_from_backup_and_share", done.returncode == 0 and "revoked" in done.stderr, done)
            done = read(task)
            check("restore_revokes_the_grants_of_the_backup",
                  done.returncode == 1 and "task_revoked" in done.stdout, done)
            cap("destroy", "--yes")
            done = cap("restore", backup, "--share-file", share, "--keep-grants")
            check("restore_can_keep_the_grants", done.returncode == 0, done)
            done = read(task)
            check("restored_instance_keeps_the_grant", done.returncode == 0, done)
            done = read(task)
            check("budget_used_before_the_backup_still_counts",
                  done.returncode == 1 and "budget_exhausted" in done.stdout, done)
            done = cap("grant", "--repository-id", "1001", "--issues")
            issues = done.stdout.split("\n")[0]
            listed = cap("read", "--task", issues, "--repository-id", "1001", "--issues")
            one = cap("read", "--task", issues, "--repository-id", "1001", "--issue", "1")
            check("owner_grants_issues_and_the_agent_reads_them",
                  listed.returncode == 0 and "synthetic issue 1" in listed.stdout
                  and one.returncode == 0 and "synthetic body" in one.stdout, listed)
            asked = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
                "name": "read_issue", "arguments": {"task": issues, "repository_id": 1001, "number": 1}}}
            done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "mcp.py"), "--name", name],
                                  input=json.dumps(asked) + "\n", capture_output=True, text=True, timeout=300)
            check("agent_reads_an_issue_over_mcp",
                  '"isError": false' in done.stdout and "synthetic body" in done.stdout, done)
            done = read(issues)
            check("issue_task_reads_no_files", done.returncode == 1 and "operation_not_granted" in done.stdout, done)
            done = cap("grant", "--repository-id", "1001", "--token", "contents:read")
            short = done.stdout.strip()
            check("owner_grants_token_delivery", done.returncode == 0 and short.startswith("task-"), done)
            probe = "import os; print(len(os.environ.get('GITHUB_TOKEN', '')) > 10)"
            done = cap("token", "--task", short, "--repository-id", "1001", "--", sys.executable, "-c", probe)
            check("a_program_receives_a_token_in_its_environment", done.stdout.strip() == "True", done)
            helper = [sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "--name", name, "git-credential",
                      "--task", short, "--repository-id", "1001", "get"]
            done = subprocess.run(helper, input="protocol=https\nhost=github.com\n", capture_output=True, text=True,
                                  timeout=900)
            handed = done.stdout.partition("password=")[2].strip()
            check("git_receives_a_new_token_when_it_asks", "username=x-access-token" in done.stdout and len(handed) > 10)
            done = subprocess.run(helper, input="protocol=https\nhost=example.com\n", capture_output=True, text=True,
                                  timeout=900)
            check("another_host_receives_no_token", done.returncode == 0 and not done.stdout, done)
            logs = subprocess.run(["docker", "logs", f"cap-live-{name}-broker"], capture_output=True, text=True)
            audit = subprocess.run(["docker", "run", "--rm", "--network", "none", "--user", "0", "--volume",
                                    f"cap-live-{name}-audit:/vol:ro", f"cap-live-{name}:local", "cat", "/vol/audit.jsonl"],
                                   capture_output=True, text=True)
            check("delivery_is_recorded_without_the_token",
                  '"delivered"' in audit.stdout and bool(handed) and handed not in audit.stdout + logs.stdout)
            done = cap("token", "--task", issues, "--repository-id", "1001", "--", sys.executable, "-c", probe)
            check("a_read_task_receives_no_token", "operation_not_granted" in done.stderr and not done.stdout, done)
            cap("revoke", short)
            done = cap("token", "--task", short, "--repository-id", "1001", "--", sys.executable, "-c", probe)
            check("a_revoked_task_receives_no_token", "task_revoked" in done.stderr and not done.stdout, done)
            done = cap("grant", "--repository-id", "1001")
            second = done.stdout.strip()
            done = cap("revoke", second)
            check("owner_revokes", done.returncode == 0 and "task_revoked" in read(second).stdout, done)
            operator_page(name, check, read)
            secret_delivery(name, directory, share, check)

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
            issues = cap("grant", "--repository-id", "1001", "--issues").stdout.split("\n")[0]
            done = cap("read", "--task", issues, "--repository-id", "1001", "--issues")
            check("pilot_instance_lists_issues",
                  done.returncode == 0 and "synthetic issue 1" in done.stdout and "revoked_confirmed" in done.stdout,
                  done)
            done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), "--name", name, "secret",
                                   "set", "demo", "API_KEY"], input="x", capture_output=True, text=True, timeout=300)
            check("pilot_has_no_secret_store", done.returncode != 0 and "no secret store" in done.stderr)
            done = cap("grant", "--repository-id", "1001", "--token", "contents:read")
            check("pilot_without_the_option_delivers_no_token",
                  done.returncode != 0 and "does not deliver tokens" in done.stderr, done)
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
