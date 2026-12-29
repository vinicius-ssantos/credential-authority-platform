#!/usr/bin/env python3
"""Database reads through the broker: identity, task policy and audit around a short-lived PostgreSQL login.

Real PostgreSQL with verified TLS and the lab's custody; synthetic rows. The caller never holds the login.
"""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from postgres import CREATE, DOCKERFILE, REVOKE, SERVER, SETUP  # noqa: E402
from run import Lab, denied, docker, revision  # noqa: E402

ROWS = [[1, "synthetic fixture row"]]


class DatabaseLab(Lab):
    def __init__(self):
        super().__init__()
        self.database_image = self.id + "-postgres:local"
        self.superuser, self.manager = secrets.token_hex(24), secrets.token_hex(24)

    def psql(self, statement, user="postgres", database="app"):
        """Over the container's local socket: the lab driver's own view, never the broker's."""
        return docker("exec", "--interactive", self.name("postgres"), "psql", "-X", "-q", "-At", "-v",
                      "ON_ERROR_STOP=1", "-U", user, "-d", database, stdin=statement + "\n", check=False)

    def before_enroll(self):
        docker("build", "--quiet", "--tag", self.database_image, "--file", str(DOCKERFILE),
               str(DOCKERFILE.parent / "cap"))
        pki = json.loads(docker("run", "--rm", "--network", "none", self.image,
                                "python", "-m", "cap.custody", "pki", "postgres").stdout)
        os.environ.update(POSTGRES_PASSWORD=self.superuser, TLS_CA=pki["ca"], TLS_OTHER_CA=pki["ca"],
                          TLS_CERT=pki["cert"], TLS_KEY=pki["key"])
        docker("run", "--detach", "--name", self.name("postgres"), "--network", self.name("backend"),
               "--network-alias", "postgres", "--env", "POSTGRES_PASSWORD", "--env", "POSTGRES_DB=app",
               "--env", "TLS_CA", "--env", "TLS_OTHER_CA", "--env", "TLS_CERT", "--env", "TLS_KEY",
               "--entrypoint", "sh", self.database_image, "-c", SERVER)
        for _ in range(60):
            # TCP answers only once initialization is over, unlike the temporary server's socket.
            if not docker("exec", self.name("postgres"), "pg_isready", "-h", "127.0.0.1", check=False).returncode:
                break
            time.sleep(1)
        done = self.psql(f"\\set manager '{self.manager}'\n" + SETUP)
        if done.returncode:
            raise RuntimeError("database setup failed: " + done.stderr[-300:])
        with tempfile.TemporaryDirectory() as staging:
            authority = Path(staging) / "database-ca.crt"
            authority.write_text(pki["ca"])
            authority.chmod(0o644)
            docker("cp", str(authority), f"{self.name('bao')}:/database-ca.crt")
        self.environment += ["--env", "CAP_DATABASE=" + json.dumps(
            {"manager_password": self.manager, "ca": pki["ca"], "creation": [CREATE], "revocation": REVOKE})]

    def read(self, task="task-db", database="app", **extra):
        return self.call(task=task, request={"operation": "db.list_items", "database": database, **extra})

    def logins(self):
        """Roles custody created and has not removed."""
        return int(self.psql("SELECT count(*) FROM pg_roles WHERE rolname LIKE 'v-%'").stdout.strip())

    def audit(self):
        return [json.loads(line) for line in
                self.py("broker", "print(open('/vol/audit/audit.jsonl').read())").splitlines() if line]

    def read_while_removal_is_blocked(self):
        """Hold the query open, give the login a privilege so it cannot be dropped, then let it finish."""
        holder = subprocess.Popen(
            ["docker", "exec", self.name("postgres"), "psql", "-X", "-q", "-U", "postgres", "-d", "app", "-c",
             "BEGIN; LOCK TABLE items IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep(6); COMMIT;"],
            stdout=subprocess.DEVNULL)
        time.sleep(1)
        with ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.read, "task-db-again")
            login = ""
            while not login and not pending.done():
                login = self.psql("SELECT usename FROM pg_stat_activity WHERE usename LIKE 'v-%'").stdout.strip()
            during = self.logins()
            if login:
                self.psql(f'GRANT SELECT ON hidden TO "{login}"')
            reply = pending.result()
        holder.wait(timeout=30)
        return login, during, reply

    def down(self):
        docker("rm", "--force", "--volumes", self.name("postgres"), check=False)
        super().down()
        docker("image", "rm", "--force", self.database_image, check=False)


def scenarios(lab):
    reply = lab.read()
    body = reply["body"]
    lab.check("granted_task_reads_the_table", reply["status"] == 200 and body.get("result") == {"rows": ROWS}
              and body.get("grant_state") == "revoked_confirmed", reply)
    lab.check("reply_carries_no_login", set(body) == {"decision", "correlation_id", "result", "grant_state"}, body)
    lab.check("login_is_gone_after_the_reply", lab.logins() == 0, lab.logins())
    states = [e["state"] for e in lab.audit()
              if e.get("event") == "grant" and e.get("grant_id") == body.get("correlation_id")]
    lab.check("audit_shows_the_whole_lease", states == ["requested", "issued", "revoked_confirmed"], states)
    lab.check("each_read_gets_its_own_login_and_leaves_none", lab.read()["status"] == 200 and lab.logins() == 0)

    for label, reply, reason in (
            ("database_outside_the_task", lab.read(database="other"), "database_not_granted"),
            ("granted_but_unconfigured_database", lab.read("task-db-missing", "reports"), "database_unavailable"),
            ("repository_task_cannot_query", lab.read("task-read"), "operation_not_granted"),
            ("database_task_cannot_read_repositories", lab.call(task="task-db"), "operation_not_granted"),
            ("caller_supplied_sql", lab.read(sql="SELECT * FROM hidden"), "invalid_request"),
            ("unknown_task", lab.read("task-nothing"), "unknown_task")):
        lab.check(label + "_denied", denied(reply, reason), reply)

    version = int(lab.py("broker", "import json;print(json.load(open('/vol/registry/policy.json'))['version'])"))
    changed, _ = lab.administer({"action": "revoke_task", "task_id": "task-db", "expected_version": version})
    reply = lab.read()
    lab.check("revoked_task_denied", "version" in changed and denied(reply, "task_revoked"), (changed, reply))

    lab.check("client_cannot_reach_the_database", docker(
        "exec", lab.name("client"), "python", "-c",
        "import socket;socket.create_connection(('postgres',5432),2)", check=False).returncode != 0)

    version += 1
    task = {"id": "task-db-again", "principal": "agent-a", "project": "alpha", "environment": "lab",
            "operations": ["db.list_items"], "repository_ids": [], "databases": ["app"],
            "expires_at": int(time.time()) + 600, "max_operations": 10}
    changed, _ = lab.administer({"action": "grant_task", "task": task, "expected_version": version})
    lab.check("administrator_grants_a_database_task", "version" in changed
              and lab.read("task-db-again")["status"] == 200, changed)
    login, during, reply = lab.read_while_removal_is_blocked()
    lab.check("one_login_exists_while_the_query_runs", bool(login) and during == 1, (bool(login), during))
    lab.check("failed_removal_is_reported_unconfirmed",
              reply["body"].get("grant_state") == "revocation_unconfirmed" and lab.logins() == 1,
              (reply, lab.logins()))
    docker("pause", lab.name("postgres"))
    try:
        reply = lab.read("task-db-again")
    finally:
        docker("unpause", lab.name("postgres"))
    lab.check("database_down_refuses_the_read", reply["status"] >= 400 and "result" not in reply["body"], reply)
    docker("pause", lab.name("bao"))
    try:
        reply = lab.read("task-db-again")
    finally:
        docker("unpause", lab.name("bao"))
    lab.check("custody_down_refuses_the_read", reply["status"] >= 400 and "result" not in reply["body"], reply)

    # Whatever those outages left, no lease may claim a revocation while its login still works.
    logs = "".join(sum(([r.stdout, r.stderr] for r in [docker("logs", lab.name("broker"))]), []))
    record = logs + json.dumps(lab.audit()) + "".join(lab.outputs)
    lab.check("no_login_or_password_in_logs_audit_or_replies",
              bool(login) and login not in record and "v-token" not in record and lab.manager not in record)


def main():
    lab = DatabaseLab()
    error = None
    try:
        lab.up()
        scenarios(lab)
    except Exception as failure:
        error = f"{type(failure).__name__}: {failure}"
        print("ERROR", error, flush=True)
    finally:
        lab.down()
    failed = [label for label, result in lab.checks.items() if result != "PASS"]
    print(json.dumps({"revision": revision(), "passed": len(lab.checks) - len(failed), "failed": failed,
                      "error": error}))
    return 1 if failed or error else 0


if __name__ == "__main__":
    sys.exit(main())
