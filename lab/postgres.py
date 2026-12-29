#!/usr/bin/env python3
"""Qualify short-lived PostgreSQL credentials from OpenBao's database engine in a disposable lab.

Everything is synthetic. Connections to the database require TLS with a verified server name. Custody runs in
development mode (in memory, its own API without TLS): this qualifies the
database grant contract only, not custody hardening (see run.py) nor the broker (see database_broker.py).
"""
import json
import os
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path

from run import BAO_IMAGE, create_network, docker, revision
from scope import scope

DOCKERFILE = Path(__file__).resolve().parent / "Dockerfile.postgres"
BASE_IMAGE = next(line.split()[1] for line in DOCKERFILE.read_text().splitlines() if line.startswith("FROM "))
NOT_TESTED = [
    "CAP broker integration here; it is checked by lab/database_broker.py for one named read",
    "TLS to custody, certificate rotation and client certificates; custody storage, seal and backup for this engine",
    "Managed PostgreSQL services, replicas, connection poolers and other major versions",
    "Row level security, functions with elevated rights and extensions",
    "Independent human review and production qualification",
]
# Certificates come from a throwaway CA in the lab's custody (the database image has no openssl). Only TLS
# connections are admitted: the file has no plain "host" line.
SERVER = """
set -e
mkdir -m 755 /tmp/tls && cd /tmp/tls
printf '%s\\n' "$TLS_CA" > ca.crt
printf '%s\\n' "$TLS_OTHER_CA" > other.crt
printf '%s\\n' "$TLS_CERT" > server.crt
printf '%s\\n' "$TLS_KEY" > server.key
unset TLS_KEY
printf 'local all all trust\\nhostssl all all all scram-sha-256\\n' > hba
chown postgres server.key server.crt hba && chmod 600 server.key && chmod 644 ca.crt other.crt server.crt hba
exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/tls/server.crt \\
  -c ssl_key_file=/tmp/tls/server.key -c hba_file=/tmp/tls/hba
"""
SETUP = """
CREATE TABLE items (id int primary key, label text);
INSERT INTO items VALUES (1, 'synthetic fixture row');
CREATE TABLE hidden (value text);
REVOKE TEMPORARY, CONNECT ON DATABASE app FROM PUBLIC;
REVOKE TEMPORARY, CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE TEMPORARY, CONNECT ON DATABASE template1 FROM PUBLIC;
CREATE ROLE cap_reader NOLOGIN;
GRANT CONNECT ON DATABASE app TO cap_reader;
GRANT SELECT ON items TO cap_reader;
CREATE ROLE cap_vault LOGIN CREATEROLE PASSWORD :'manager';
GRANT CONNECT ON DATABASE app TO cap_vault;
GRANT cap_reader TO cap_vault WITH ADMIN OPTION;
GRANT pg_signal_backend TO cap_vault;
"""
CREATE = ("CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}' "
          "IN ROLE cap_reader CONNECTION LIMIT 2;")
# Disable logins first, then close what is open, then remove.
REVOKE = ['ALTER ROLE "{{name}}" NOLOGIN;',
          "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = '{{name}}';",
          'DROP ROLE IF EXISTS "{{name}}";']


class Database:
    def __init__(self):
        self.id = "cap-lab-" + scope() + uuid.uuid4().hex[:8]
        self.checks, self.outputs, self.secrets = {}, [], set()
        self.root, self.superuser, self.manager = (self.secret() for _ in range(3))

    def secret(self):
        value = secrets.token_hex(24)
        self.secrets.add(value)
        return value

    def name(self, part):
        return f"{self.id}-{part}"

    def check(self, label, condition, observed=None):
        self.checks[label] = "PASS" if condition else "FAIL"
        line = f"{self.checks[label]:4} {label}" + ("" if condition else f"  observed={self.redact(observed)}")
        self.outputs.append(line)
        print(line, flush=True)

    def redact(self, value):
        text = str(value)
        for secret in self.secrets:
            text = text.replace(secret, "<redacted>")
        return text

    def up(self):
        self.image = self.id + ":local"
        docker("build", "--quiet", "--tag", self.image, "--file", str(DOCKERFILE), str(DOCKERFILE.parent / "cap"))
        create_network(self.id, internal=True)
        os.environ.update(POSTGRES_PASSWORD=self.superuser, BAO_DEV_ROOT_TOKEN_ID=self.root)
        docker("run", "--detach", "--name", self.name("bao"), "--network", self.id, "--network-alias", "bao",
               "--env", "BAO_DEV_ROOT_TOKEN_ID", BAO_IMAGE, "server", "-dev", "-dev-listen-address=0.0.0.0:8200")
        self.wait(lambda: self.bao(self.root, "status").returncode == 0, "custody")
        self.certificates()
        docker("run", "--detach", "--name", self.name("postgres"), "--network", self.id,
               "--network-alias", "postgres", "--env", "POSTGRES_PASSWORD", "--env", "POSTGRES_DB=app",
               "--env", "TLS_CA", "--env", "TLS_OTHER_CA", "--env", "TLS_CERT", "--env", "TLS_KEY",
               "--entrypoint", "sh", self.image, "-c", SERVER)
        self.wait(lambda: self.sql(self.superuser, "postgres", "SELECT 1").returncode == 0, "postgres")
        done = self.sql(self.superuser, "postgres", SETUP, variables={"manager": self.manager})
        if done.returncode:
            raise RuntimeError("database setup failed: " + self.redact(done.stderr[-400:]))

    def certificates(self):
        """Two independent CAs, and a server certificate from the first."""
        for mount in ("ca", "other"):
            self.admin("secrets", "enable", f"-path={mount}", "pki")
            made = json.loads(self.admin("write", "-format=json", f"{mount}/root/generate/internal",
                                         f"common_name=cap-lab-{mount}", "ttl=24h"))
            os.environ["TLS_CA" if mount == "ca" else "TLS_OTHER_CA"] = made["data"]["certificate"]
        self.admin("write", "ca/roles/server", "allowed_domains=postgres", "allow_bare_domains=true")
        issued = json.loads(self.admin("write", "-format=json", "ca/issue/server", "common_name=postgres",
                                       "ttl=12h"))["data"]
        os.environ.update(TLS_CERT=issued["certificate"], TLS_KEY=issued["private_key"])
        self.secrets.add(issued["private_key"])

    def wait(self, ready, what):
        for _ in range(60):
            if ready():
                return
            time.sleep(1)
        raise RuntimeError(what + " not ready")

    def sql(self, password, user, statement, database="app", variables=None, mode="verify-full", ca="ca"):
        """Password login over the network (never the trusted loopback); the password travels on stdin."""
        settings = "".join(f"\\set {k} '{v}'\n" for k, v in (variables or {}).items())
        return docker("exec", "--interactive", "--env", "PGSSLMODE=" + mode,
                      "--env", f"PGSSLROOTCERT=/tmp/tls/{ca}.crt", self.name("postgres"), "sh", "-c",
                      'IFS= read -r PGPASSWORD; export PGPASSWORD; exec psql -X -q -At -v ON_ERROR_STOP=1 '
                      f'-h postgres -U "$1" -d "$2"', "sh", user, database,
                      stdin=f"{password}\n{settings}{statement}\n", check=False, timeout=60)

    def bao(self, token, *args, stdin=None, timeout=60):
        os.environ["BAO_TOKEN"] = token
        return docker("exec", "--interactive", "--env", "BAO_TOKEN", "--env", "BAO_ADDR=http://127.0.0.1:8200",
                      self.name("bao"), "bao", *args, stdin=stdin, check=False, timeout=timeout)

    def admin(self, *args, stdin=None):
        done = self.bao(self.root, *args, stdin=stdin)
        if done.returncode:
            raise RuntimeError(f"custody {args[0]} failed: " + self.redact(done.stderr[-400:]))
        return done.stdout

    def configure(self):
        self.admin("secrets", "enable", "database")
        for ca in ("ca", "other"):
            pem = os.environ["TLS_CA" if ca == "ca" else "TLS_OTHER_CA"] + "\n"
            docker("exec", "--interactive", self.name("bao"), "sh", "-c", f"cat > /tmp/{ca}.crt", stdin=pem)

        def connection(options):
            return json.dumps({
                "plugin_name": "postgresql-database-plugin", "allowed_roles": "reader,short,other",
                "connection_url": "postgresql://{{username}}:{{password}}@postgres:5432/app?" + options,
                "username": "cap_vault", "password": self.manager})
        for label, options in (("custody_refuses_an_unverified_server", "sslmode=verify-full&sslrootcert=/tmp/other.crt"),
                               ("custody_cannot_connect_without_tls", "sslmode=disable")):
            done = self.bao(self.root, "write", "database/config/app", "-", stdin=connection(options))
            expected = "certificate" if "verify" in options else "no pg_hba.conf entry"
            self.check(label, done.returncode != 0 and expected in done.stderr, done.stderr)
        self.admin("write", "database/config/app", "-",
                   stdin=connection("sslmode=verify-full&sslrootcert=/tmp/ca.crt"))
        for role, ttl, maximum in (("reader", "60s", "120s"), ("short", "8s", "8s"), ("other", "60s", "60s")):
            self.admin("write", f"database/roles/{role}", "-", stdin=json.dumps({
                "db_name": "app", "creation_statements": [CREATE], "revocation_statements": REVOKE,
                "default_ttl": ttl, "max_ttl": maximum}))
        self.admin("policy", "write", "issuer", "-", stdin="\n".join([
            'path "database/creds/reader" { capabilities = ["read"] }',
            'path "database/creds/short" { capabilities = ["read"] }',
            # Revocation is limited to the leases of the roles this token may issue.
            'path "sys/leases/revoke/database/creds/reader/*" { capabilities = ["update"] }',
            'path "sys/leases/revoke/database/creds/short/*" { capabilities = ["update"] }',
            'path "sys/leases/renew" { capabilities = ["update"] }']))
        self.issuer = json.loads(self.admin("token", "create", "-policy=issuer", "-no-default-policy",
                                            "-format=json"))["auth"]["client_token"]
        self.secrets.add(self.issuer)

    def issue(self, role="reader"):
        done = self.bao(self.issuer, "read", "-format=json", f"database/creds/{role}")
        if done.returncode:
            raise RuntimeError("issuance failed: " + self.redact(done.stderr[-300:]))
        reply = json.loads(done.stdout)
        self.secrets.add(reply["data"]["password"])
        return reply["data"]["username"], reply["data"]["password"], reply["lease_id"], reply["lease_duration"]

    def revoke(self, lease, timeout=60):
        return self.bao(self.issuer, "lease", "revoke", "-sync", lease, timeout=timeout)

    def session(self, user, password):
        """A connection held open in the background."""
        already = self.sessions(user)
        process = subprocess.Popen(
            ["docker", "exec", "--interactive", "--env", "PGSSLMODE=verify-full",
             "--env", "PGSSLROOTCERT=/tmp/tls/ca.crt", self.name("postgres"), "sh", "-c",
             'IFS= read -r PGPASSWORD; export PGPASSWORD; exec psql -X -q -At -h postgres -U "$1" -d app', "sh", user],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        process.stdin.write(f"{password}\nSELECT pg_sleep(300);\n")
        process.stdin.flush()
        self.wait(lambda: self.sessions(user) == already + 1, "session")
        return process

    def sessions(self, user):
        done = self.sql(self.superuser, "postgres",
                        f"SELECT count(*) FROM pg_stat_activity WHERE usename = '{user}'")
        return int(done.stdout.strip() or -1)

    def exists(self, user):
        done = self.sql(self.superuser, "postgres", f"SELECT count(*) FROM pg_roles WHERE rolname = '{user}'")
        return done.stdout.strip() != "0"

    def seconds_left(self, user):
        """Time until the database itself stops accepting the login."""
        done = self.sql(self.superuser, "postgres",
                        f"SELECT extract(epoch from rolvaliduntil - now()) FROM pg_roles WHERE rolname = '{user}'")
        return float(done.stdout.strip())

    def login(self, user, password):
        return self.sql(password, user, "SELECT 1").returncode == 0

    def down(self):
        for part in ("postgres", "bao"):
            docker("unpause", self.name(part), check=False)
            docker("rm", "--force", "--volumes", self.name(part), check=False)
        docker("network", "rm", self.id, check=False)
        docker("image", "rm", "--force", self.id + ":local", check=False)
        left = [docker(kind, "ls", *flags, "--filter", f"name={self.id}", "--quiet").stdout.strip()
                for kind, flags in (("container", ("--all",)), ("network", ()))]
        self.check("cleanup_leaves_nothing", not any(left), left)


def scenarios(lab):
    user, password, lease, duration = lab.issue()
    read = lab.sql(password, user, "SELECT label FROM items")
    lab.check("issued_login_reads_granted_table", read.stdout.strip() == "synthetic fixture row", read.stderr)
    lab.check("lifetime_is_the_role_ttl", duration == 60, duration)
    encrypted = lab.sql(password, user, "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
    lab.check("issued_login_uses_tls", encrypted.stdout.strip() == "t", encrypted.stderr)
    plain = lab.sql(password, user, "SELECT 1", mode="disable")
    lab.check("login_without_tls_refused", plain.returncode != 0 and "no pg_hba.conf entry" in plain.stderr,
              plain.stderr)
    foreign_ca = lab.sql(password, user, "SELECT 1", ca="other")
    lab.check("client_refuses_an_unverified_server", foreign_ca.returncode != 0
              and "certificate verify failed" in foreign_ca.stderr, foreign_ca.stderr)
    lab.check("wrong_password_refused", not lab.login(user, "not-the-password"))
    for label, statement in (("ungranted_table", "SELECT * FROM hidden"),
                             ("insert", "INSERT INTO items VALUES (2, 'x')"),
                             ("update", "UPDATE items SET label = 'x'"),
                             ("delete", "DELETE FROM items"),
                             ("create_table", "CREATE TABLE mine (x int)"),
                             ("temporary_table", "CREATE TEMPORARY TABLE mine (x int)"),
                             ("create_role", "CREATE ROLE mine"),
                             ("assume_manager", "SET ROLE cap_vault"),
                             ("run_program", "COPY items TO PROGRAM 'id'")):
        done = lab.sql(password, user, statement)
        lab.check(f"denied_{label}", done.returncode != 0 and ("denied" in done.stderr or "must be" in done.stderr),
                  done.stderr)
    for other in ("postgres", "template1"):
        done = lab.sql(password, user, "SELECT 1", database=other)
        lab.check(f"denied_database_{other}", done.returncode != 0 and "denied" in done.stderr, done.stderr)

    second = lab.issue()
    lab.check("each_issuance_is_a_distinct_login", second[0] != user and second[1] != password)

    held = [lab.session(user, password), lab.session(user, password)]
    third = lab.sql(password, user, "SELECT 1")
    lab.check("connection_limit_enforced", third.returncode != 0 and "too many connections" in third.stderr,
              third.stderr)
    done = lab.revoke(lease)
    lab.check("revoke_succeeds", done.returncode == 0, done.stderr)
    lab.check("revoked_login_refused", not lab.login(user, password))
    lab.check("revoked_open_sessions_terminated", lab.sessions(user) == 0, lab.sessions(user))
    lab.check("revoked_role_removed", not lab.exists(user))
    lab.check("revocation_leaves_other_grant_working", lab.login(second[0], second[1]))
    for process in held:
        process.kill()

    renewed = lab.bao(lab.issuer, "lease", "renew", "-format=json", "-increment=3600", second[2])
    ttl = json.loads(renewed.stdout or "{}").get("lease_duration", 0)
    lab.check("renewal_capped_at_maximum", renewed.returncode == 0 and 0 < ttl <= 120, ttl)

    for label, args in (("read_connection_config", ("read", "database/config/app")),
                        ("issue_other_role", ("read", "database/creds/other")),
                        ("change_role", ("write", "database/roles/reader", "default_ttl=1h")),
                        ("rotate_manager", ("write", "-f", "database/rotate-root/app"))):
        done = lab.bao(lab.issuer, *args)
        lab.check(f"issuer_token_cannot_{label}", done.returncode != 0 and "permission denied" in done.stderr,
                  done.stderr)

    foreign = json.loads(lab.admin("read", "-format=json", "database/creds/other"))
    lab.secrets.add(foreign["data"]["password"])
    done = lab.revoke(foreign["lease_id"])
    lab.check("issuer_token_cannot_revoke_another_roles_grant", done.returncode != 0
              and "permission denied" in done.stderr
              and lab.login(foreign["data"]["username"], foreign["data"]["password"]), done.stderr)

    user, password, lease, _ = lab.issue("short")
    held = lab.session(user, password)
    time.sleep(16)
    lab.check("expired_login_refused", not lab.login(user, password))
    lab.check("expired_session_terminated_and_role_removed", lab.sessions(user) == 0 and not lab.exists(user))
    held.kill()

    # Expiry without custody: the database enforces VALID UNTIL for new logins only.
    user, password, lease, _ = lab.issue("short")
    held = lab.session(user, password)
    docker("pause", lab.name("bao"))
    left = lab.seconds_left(user)
    # Custody writes the database deadline a few seconds after the lease ends.
    lab.check("database_deadline_within_6s_of_the_lease", left <= 8 + 6, left)
    time.sleep(max(left, 0) + 1)
    lab.check("custody_down_expired_login_still_refused", not lab.login(user, password))
    lab.check("limitation_custody_down_open_session_survives_expiry", lab.sessions(user) == 1, lab.sessions(user))
    docker("unpause", lab.name("bao"))
    lab.wait(lambda: not lab.exists(user), "expiry after custody returned")
    lab.check("custody_back_expired_session_terminated", lab.sessions(user) == 0, lab.sessions(user))
    held.kill()

    user, password, lease, _ = lab.issue()
    docker("pause", lab.name("postgres"))
    try:
        failed = lab.revoke(lease, timeout=150).returncode != 0
    except subprocess.TimeoutExpired:
        failed = True
    finally:
        docker("unpause", lab.name("postgres"))
    lab.check("revocation_with_database_down_is_not_reported_as_success", failed)
    lab.wait(lambda: lab.revoke(lease).returncode == 0 and not lab.exists(user), "revocation retry")
    lab.check("revocation_retried_after_database_returns", not lab.login(user, password))

    lab.admin("write", "-f", "database/rotate-root/app")
    lab.check("rotation_retires_the_old_manager_password", not lab.login("cap_vault", lab.manager))
    user, password, lease, _ = lab.issue()
    lab.check("issuance_works_after_rotation", lab.login(user, password))
    lab.check("revocation_works_after_rotation", lab.revoke(lease).returncode == 0 and not lab.login(user, password))


def main():
    lab = Database()
    error = None
    try:
        lab.up()
        lab.configure()
        scenarios(lab)
    except Exception as failure:  # Report, then clean up.
        error = lab.redact(f"{type(failure).__name__}: {failure}")
        print("ERROR", error, flush=True)
    finally:
        lab.down()
    lab.check("no_credential_in_outputs", not any(s in o for s in lab.secrets for o in lab.outputs))
    failed = [k for k, v in lab.checks.items() if v != "PASS"]
    report = {"revision": revision(), "images": {"postgres": BASE_IMAGE + " + lab/Dockerfile.postgres", "custody": BAO_IMAGE},
              "status": "FAIL" if failed or error else "PASS", "error": error,
              "passed": len(lab.checks) - len(failed), "failed": failed, "not_tested": NOT_TESTED}
    print(json.dumps({k: report[k] for k in ("revision", "status", "passed", "failed", "error")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
