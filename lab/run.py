#!/usr/bin/env python3
"""Build the disposable lab, run every scenario against real containers, report, clean up."""
import argparse
import json
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from scope import scope

LAB = Path(__file__).resolve().parent
BAO_IMAGE = ("ghcr.io/openbao/openbao@sha256:"
             "6e7c059d654591ae0bc342e9d86d7f8e8c63ecc3353d1b7ea9087da302969908")
VOLUMES = ("registry", "client", "broker", "provider", "operator", "state", "audit", "control",
           "admin", "adminkey", "bao", "restore", "ledger")
NOT_TESTED = [
    "Live GitHub App issuance, expiry and revocation (the provider is an emulator)",
    "TLS to the emulator; certificate revocation and rotation; an external PKI",
    "OIDC federation or a JWKS identity provider; clock failure",
    "Independence of operator, recovery, evidence and host (one operator, one Docker daemon)",
    "Split unseal shares, auto-unseal or HSM, custody audit device",
    "Loss of the audit log itself (it has no backup); outstanding provider grants after a key compromise",
    "Ledger and its checkpoint rolled back together",
    "Off-host backup, backup encryption beyond the engine's own, restore on another host",
    "Provider token expiry by elapsed time",
    "Independent human review, dedicated security review and production qualification",
]


def docker(*args, check=True, timeout=300, stdin=None):
    result = subprocess.run(("docker",) + args, input=stdin, capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f"docker {args[0]} failed: {result.stderr.strip()[-600:]}")
    return result


def create_network(name, internal):
    """A user network. A host whose predefined pools are used up gets a small subnet of its own instead."""
    flags = ["network", "create", *(["--internal"] if internal else [])]
    result = docker(*flags, name, check=False)
    for _ in range(20):
        if not result.returncode:
            return
        if "address pools" not in result.stderr:
            break
        subnet = f"10.{200 + secrets.randbelow(50)}.{secrets.randbelow(256)}.0/24"
        result = docker(*flags, "--subnet", subnet, name, check=False)
    if result.returncode:
        raise RuntimeError("docker network failed: " + result.stderr.strip()[-600:])


class Lab:
    def __init__(self, config=None, pem=None, api_url="http://provider:8081", egress=False):
        self.config, self.pem, self.api_url, self.egress = config, pem, api_url, egress
        self.environment = ["--env", "CAP_PROVIDER_CONFIG=" + json.dumps(config)] if config else []
        self.id = "cap-lab-" + scope() + uuid.uuid4().hex[:8]
        self.image = self.id + ":local"
        self.checks = {}
        self.outputs = []
        self.tokens = set()
        self.custody_ca = ""

    def name(self, part):
        return f"{self.id}-{part}"

    def check(self, label, condition, observed=None):
        self.checks[label] = "PASS" if condition else "FAIL"
        print(f"{self.checks[label]:4} {label}" + ("" if condition else f"  observed={observed}"), flush=True)

    def mounts(self, spec):
        return [arg for volume, mode in spec
                for arg in ("--volume", f"{self.name(volume)}:/vol/{volume}:{mode}")]

    def run(self, part, networks, mounts, command, detach=True, extra=(), stdin=None):
        hardening = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "256m",
                     "--read-only", "--tmpfs", "/tmp"]
        args = ["create", "--name", self.name(part), "--network", self.name(networks[0]),
                "--network-alias", part, *hardening, *self.mounts(mounts), *extra,
                *(["--interactive"] if stdin else []), self.image,
                "python", "-m", *command]
        docker(*args)
        for network in networks[1:]:
            docker("network", "connect", "--alias", part, self.name(network), self.name(part))
        if detach:
            docker("start", self.name(part))
            return None
        flags = ["--attach"] + (["--interactive"] if stdin else [])
        result = docker("start", *flags, self.name(part), check=False, stdin=stdin)
        docker("rm", "--force", self.name(part))
        return result

    def py(self, part, code, check=True):
        return docker("exec", self.name(part), "python", "-c", code, check=check).stdout.strip()

    def bootstrap(self, action, stdin=None):
        every = [(v, "rw") for v in VOLUMES if v not in ("bao", "restore")]
        result = self.run("bootstrap", ["backend"], every, ["cap.bootstrap", action], detach=False,
                          extra=[*self.environment, "--env", "CAP_CUSTODY_CA=" + self.custody_ca], stdin=stdin)
        if result.returncode:
            raise RuntimeError("bootstrap failed: " + result.stderr[-600:])

    def recovery(self, *command):
        result = self.run("recovery", ["backend"], self.recovery_mounts(command[0]), ["cap.recovery", *command],
                          detach=False)
        self.outputs.append(result.stdout + result.stderr)
        return result.returncode, json.loads(result.stdout or "{}")

    def recovery_mounts(self, command):
        """Only settlement appends to the audit log; every other recovery command reads it."""
        return [("audit", "rw" if command == "settle" else "ro"), ("state", "rw"), ("control", "rw"),
                ("operator", "rw")]

    def tool(self, mounts, *command):
        """One-shot container with exactly the listed volumes."""
        return self.run("tool", ["backend"], mounts, list(command), detach=False)

    def administer(self, change, key="/vol/adminkey/admin.pem", subject="operator", token=None):
        """Sign with the administrator's key in one container, apply in another that never sees it."""
        raw = json.dumps(change)
        if token is None:
            holder = "adminkey" if key.startswith("/vol/adminkey/") else "client"
            signed = self.tool([(holder, "ro")], "cap.registry", "sign", key, "cap-lab-administration", subject, raw)
            token = signed.stdout.strip()
        result = self.tool([("registry", "rw"), ("admin", "rw")], "cap.registry", "apply", token, raw)
        self.outputs.append(result.stdout + result.stderr)
        return json.loads(result.stdout or "{}"), token

    def public_key(self, name):
        return self.py("client", f"print(open('/vol/client/{name}.pub').read())") + "\n"

    def call(self, path="README.md", task="task-read", operation="repo.read_content",
             repository=1001, request=None, **spec):
        if request is None:
            request = {"operation": operation, "repository_id": repository}
            if operation == "repo.read_content":
                request["path"] = path
        spec.update(request=request, task=task)
        output = docker("exec", self.name("client"), "python", "-m", "cap.client", json.dumps(spec)).stdout
        self.outputs.append(output)
        replies = json.loads(output)
        return replies if spec.get("repeat") else replies[0]

    def stats(self):
        stats = json.loads(self.py("provider", "import urllib.request as u;"
                                   "print(u.urlopen('http://127.0.0.1:8081/_lab/stats').read().decode())"))
        self.tokens.update(stats.pop("tokens"))
        return stats

    def fault(self, **faults):
        self.py("provider", "import urllib.request as u;u.urlopen(u.Request("
                f"'http://127.0.0.1:8081/_lab/faults',data={json.dumps(faults).encode()!r},method='POST'))")

    def wait_port(self, part, host, port):
        code = f"import socket;socket.create_connection(('{host}',{port}),1)"
        for _ in range(60):
            if not docker("exec", self.name(part), "python", "-c", code, check=False).returncode:
                return
            time.sleep(0.5)
        raise RuntimeError(f"{host}:{port} not ready")

    def build(self):
        wheels = LAB / ".wheels"
        subprocess.run([sys.executable, "-m", "pip", "download", "--quiet", "--only-binary=:all:",
                        "--platform", "musllinux_1_2_x86_64", "--python-version", "3.13",
                        "--require-hashes", "-r", str(LAB / "requirements.txt"), "-d", str(wheels)],
                       check=True, timeout=300)
        docker("build", "--quiet", "--tag", self.image, str(LAB))

    def custody_node(self, part, network, volume, pki):
        """An OpenBao server with TLS. Files are copied, not mounted: see the runner note below."""
        docker("create", "--name", self.name(part), "--network", self.name(network),
               "--network-alias", part, "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "--memory", "512m", "--volume", f"{self.name(volume)}:/openbao/file",
               "--entrypoint", "bao", BAO_IMAGE, "server", "-config=/openbao.hcl")
        with tempfile.TemporaryDirectory() as staging:
            for file, text in (("openbao.hcl", (LAB / "openbao.hcl").read_text()),
                               ("tls.crt", pki["cert"]), ("tls.key", pki["key"])):
                target = Path(staging) / file
                target.write_text(text)
                target.chmod(0o644)  # Throwaway server key, readable by the image's own user.
                docker("cp", str(target), f"{self.name(part)}:/{file}")
        docker("start", self.name(part))

    def custody_pki(self):
        result = docker("run", "--rm", "--network", "none", self.image,
                        "python", "-m", "cap.custody", "pki", "bao", "bao-restore")
        return json.loads(result.stdout)

    def up(self):
        if not docker("image", "inspect", self.image, check=False).returncode == 0:
            self.build()
        if self.egress:
            create_network(self.name("egress"), internal=False)
        for network in ("ingress", "backend"):
            create_network(self.name(network), internal=True)
        for volume in VOLUMES:
            docker("volume", "create", self.name(volume))
        self.pki = self.custody_pki()
        self.custody_ca = self.pki["ca"]
        # Copied, not bind mounted: on a containerized runner the daemon cannot see checkout paths.
        self.custody_node("bao", "backend", "bao", self.pki)
        emulated = self.api_url.startswith("http://provider")
        if emulated:
            self.run("provider", ["backend"], [("provider", "ro")], ["cap.provider_stub"], extra=self.environment)
        self.before_enroll()
        self.bootstrap("enroll-import" if self.pem else "enroll", stdin=self.pem)
        self.run("broker", ["ingress", "backend"] + (["egress"] if self.egress else []),
                 [("registry", "ro"), ("broker", "ro"), ("state", "rw"), ("audit", "rw"), ("control", "ro"),
                  ("admin", "ro")],
                 ["cap.broker"], extra=("--env", "BAO_URL=https://bao:8200",
                                        "--env", f"PROVIDER_URL={self.api_url}"))
        # The client only sleeps; scenarios are exec'd into it.
        self.run("client", ["ingress"], [("client", "ro")], ["http.server", "9", "--bind", "127.0.0.1",
                                                             "--directory", "/app"])
        self.wait_port("client", "broker", 8080)
        if emulated:
            self.wait_port("provider", "127.0.0.1", 8081)

    def before_enroll(self):
        """Backends that enrollment must be able to reach start here."""

    def restart_broker(self):
        docker("start", self.name("broker"))
        self.wait_port("client", "broker", 8080)

    def down(self):
        for part in ("client", "broker", "provider", "bao", "bao-restore", "bootstrap", "recovery", "probe", "tool"):
            docker("rm", "--force", "--volumes", self.name(part), check=False)
        for volume in VOLUMES:
            docker("volume", "rm", "--force", self.name(volume), check=False)
        for network in ("ingress", "backend", "egress", "quarantine"):
            docker("network", "rm", self.name(network), check=False)
        docker("image", "rm", "--force", self.image, check=False)
        left = [docker(kind, "ls", *flags, "--filter", f"name={self.id}", "--quiet").stdout.strip()
                for kind, flags in (("container", ("--all",)), ("volume", ()), ("network", ()))]
        self.check("cleanup_leaves_nothing", not any(left), left)


def denied(reply, reason):
    return reply["status"] >= 400 and reply["body"].get("reason") == reason


def allowed(reply):
    return reply["status"] == 200 and reply["body"].get("grant_state") == "revoked_confirmed"


def scenarios(lab):
    # --- positive control ---
    reply = lab.call()
    lab.check("result_has_only_typed_fields", set(reply["body"].get("result", {})) == {"path", "sha", "content"}, reply)
    stats = lab.stats()
    lab.check("valid_read_allowed_and_revoked", allowed(reply)
              and reply["body"]["result"]["content"] == "synthetic fixture marker", reply)
    lab.check("provider_received_exact_scope", stats["last_scope"] == {
        "repository_ids": [1001], "permissions": {"contents": "read", "metadata": "read"}}, stats["last_scope"])
    lab.check("token_not_returned_to_caller", "ghs_" not in json.dumps(reply), reply)
    lab.check("metadata_only_task_allowed",
              allowed(lab.call(task="task-metadata", operation="repo.read_metadata")))

    # --- denials: none may reach the provider ---
    before = lab.stats()["issued"]
    cases = {
        "identity_wrong_audience": (lab.call(claims={"aud": "other"}), "wrong_audience"),
        "identity_expired": (lab.call(claims={"iat": -120, "exp": -60}), "expired_assertion"),
        "identity_lifetime_too_long": (lab.call(claims={"exp": 3600}), "lifetime_too_long"),
        "identity_unenrolled_key": (lab.call(key="rogue"), "bad_signature"),
        "identity_unsigned": (lab.call(unsigned=True), "unsupported_assertion"),
        "identity_unknown_subject": (lab.call(claims={"sub": "agent-z"}), "unknown_identity"),
        "identity_issued_in_future": (lab.call(claims={"iat": 60, "exp": 120}), "invalid_assertion"),
        "identity_malformed_task": (lab.call(task=["task-read"]), "invalid_assertion"),
        "identity_unknown_issuer": (lab.call(claims={"iss": "elsewhere"}), "unknown_identity"),
        "identity_body_swapped": (lab.call(send={"operation": "repo.read_metadata", "repository_id": 1001}),
                                  "request_binding_mismatch"),
        "policy_cross_project": (lab.call(**{"as": "agent-b"}), "task_not_delegated"),
        "policy_unknown_task": (lab.call(task="task-none"), "unknown_task"),
        "policy_expired_task": (lab.call(task="task-expired"), "task_expired"),
        "policy_operation_not_granted": (lab.call(task="task-metadata"), "operation_not_granted"),
        "policy_negative_repository": (lab.call(repository=1002), "repository_not_granted"),
        "policy_write_operation_unknown": (lab.call(request={"operation": "repo.write_content",
                                                             "repository_id": 1001}), "unknown_operation"),
        "policy_caller_scope_field": (lab.call(request={"operation": "repo.read_metadata", "repository_id": 1001,
                                                        "permissions": {"contents": "write"}}),
                                      "invalid_request"),
        "policy_path_traversal": (lab.call(path="../secrets"), "invalid_path"),
    }
    for label, (reply, reason) in cases.items():
        lab.check(label, denied(reply, reason), reply)
    lab.check("denials_never_reached_provider", lab.stats()["issued"] == before)

    def verify(task="task-verify", **spec):
        return lab.call(task=task, request={"operation": "identity.verify"}, **spec)

    before = lab.stats()["issued"]
    used = {"jti": "verify-replay-0001"}
    replies = [verify(claims=used)] + [verify() for _ in range(3)]
    lab.check("verify_answers_without_budget", all(
        r["status"] == 200 and r["body"]["principal"] == "agent-a" and r["body"]["task_expires_at"] > time.time()
        and set(r["body"]) == {"decision", "principal", "correlation_id", "task_expires_at"} for r in replies), replies)
    for label, reply, reason in (
            ("verify_replay_refused", verify(claims=used), "replayed_assertion"),
            ("verify_needs_the_operation", verify(task="task-read"), "operation_not_granted"),
            ("verify_expired_task", verify(task="task-verify-expired"), "task_expired"),
            ("verify_cross_principal", verify(**{"as": "agent-b"}), "task_not_delegated"),
            ("verify_unenrolled_key", verify(key="rogue"), "bad_signature"),
            ("verify_takes_no_target", lab.call(task="task-verify", request={
                "operation": "identity.verify", "repository_id": 1001}), "invalid_request")):
        lab.check(label, denied(reply, reason), reply)
    lab.check("verify_never_reached_provider", lab.stats()["issued"] == before)

    first, second = lab.call(task="task-budget"), lab.call(task="task-budget")
    lab.check("policy_budget_enforced", allowed(first) and denied(second, "budget_exhausted"), (first, second))
    before = lab.stats()["issued"]
    replies = lab.call(repeat=8)
    lab.check("concurrent_replay_admits_once",
              sum(allowed(r) for r in replies) == 1
              and sum(denied(r, "replayed_assertion") for r in replies) == 7
              and lab.stats()["issued"] == before + 1, replies)

    identity_scenarios(lab)
    policy_scenarios(lab)

    # --- network and custody boundaries ---
    probe = ("import socket\ntry:\n socket.create_connection(('{}',{}),2);print('open')\n"
             "except OSError:\n print('closed')")
    for label, part, host, port, expected in (
            ("client_reaches_broker", "client", "broker", 8080, "open"),
            ("client_cannot_reach_custody", "client", "bao", 8200, "closed"),
            ("client_cannot_reach_provider", "client", "provider", 8081, "closed"),
            ("broker_has_no_internet_egress", "broker", "1.1.1.1", 443, "closed")):
        observed = lab.py(part, probe.format(host, port))
        lab.check(label, observed == expected, observed)
    custody = json.loads(lab.py("broker", "\n".join([
        "import json", "from cap import custody as c",
        "t={'X-Vault-Token':open('/vol/broker/bao-token').read()}",
        "def s(m,p,b=None): return c.call(m,'https://bao:8200/v1/'+p,b,t['X-Vault-Token'])[0]",
        "ok={'input':'c3ludGhldGlj','signature_algorithm':'pkcs1v15'}",
        "sign='transit/sign/cap-app/sha2-256'",
        "print(json.dumps({'sign':s('POST',sign,ok),",
        "'pss':s('POST',sign,dict(ok,signature_algorithm='pss')),",
        "'algorithm_omitted':s('POST',sign,{'input':'c3ludGhldGlj'}),",
        "'prehashed':s('POST',sign,dict(ok,prehashed=True)),",
        "'batch':s('POST',sign,dict(ok,batch_input=[{'input':'c3ludGhldGlj'}])),",
        "'other_hash':s('POST','transit/sign/cap-app/sha1',ok),",
        "'other_environment':s('POST','transit/sign/cap-app-staging/sha2-256',ok),",
        "'snapshot':s('GET','sys/storage/raft/snapshot'),",
        "'read_key':s('GET','transit/keys/cap-app'),",
        "'export':s('GET','transit/export/signing-key/cap-app'),",
        "'other_key':s('POST','transit/sign/other/sha2-256',ok),",
        "'policy':s('PUT','sys/policies/acl/cap-signer',{'policy':'x'}),",
        "'new_token':s('POST','auth/token/create',{})}))"])))
    lab.check("custody_signer_can_sign", custody.pop("sign") == 200)
    lab.check("custody_signer_can_do_nothing_else", all(v == 403 for v in custody.values()), custody)

    custody_scenarios(lab)

    # --- provider faults ---
    lab.fault(issue="excess")
    reply = lab.call()
    stats = lab.stats()
    lab.check("excess_scope_refused_and_revoked",
              denied(reply, "provider_scope_mismatch") and stats["revoked"] == stats["issued"], (reply, stats))
    lab.fault(issue="ok", revoke="fail")
    reply = lab.call()
    lab.stats()
    lab.check("revocation_failure_reported_unconfirmed",
              reply["body"].get("grant_state") == "revocation_unconfirmed", reply)
    lab.fault(revoke="ok", issue="hang")
    before = lab.stats()["issued"]
    reply = lab.call()
    lab.check("issuance_timeout_unknown_without_retry",
              denied(reply, "issuance_outcome_unknown") and lab.stats()["issued"] == before + 1, reply)
    lab.fault(issue="server_error")
    before = lab.stats()["issued"]
    reply = lab.call()
    recorded = lab.py("broker", "import sqlite3;c=sqlite3.connect('/vol/state/state.sqlite');"
                      "print(c.execute('select state from grants where id=?',"
                      f"('{reply['body']['correlation_id']}',)).fetchone()[0])")
    lab.check("issuance_server_error_is_unknown_not_failed",
              denied(reply, "issuance_outcome_unknown") and recorded == "unknown"
              and lab.stats()["issued"] == before + 1, (reply, recorded))
    lab.fault(issue="ok")

    contract_scenarios(lab)
    firewall_scenarios(lab)
    lifecycle_scenarios(lab)

    # --- containment, custody seal, audit failure ---
    lab.recovery("contain", "agent-a")
    lab.check("contained_principal_denied", denied(lab.call(), "principal_contained"))
    lab.recovery("release", "agent-a")
    lab.check("released_principal_allowed", allowed(lab.call()))

    docker("restart", lab.name("bao"))
    lab.wait_port("broker", "bao", 8200)
    lab.check("sealed_custody_denies", denied(lab.call(), "custody_unavailable"))
    lab.bootstrap("unseal")
    for _ in range(20):
        reply = lab.call()
        if allowed(reply):
            break
        time.sleep(0.5)
    lab.check("unsealed_custody_resumes", allowed(reply), reply)

    before = lab.stats()["issued"]
    lab.py("broker", "import os;os.chmod('/vol/audit/audit.jsonl',0o400)")
    reply = lab.call()
    lab.py("broker", "import os;os.chmod('/vol/audit/audit.jsonl',0o600)")
    lab.check("audit_unwritable_denies_before_provider",
              denied(reply, "audit_unavailable") and lab.stats()["issued"] == before, reply)

    # --- crash between intent and outcome ---
    lab.fault(issue="hang")
    before = lab.stats()["issued"]
    pending = subprocess.Popen(["docker", "exec", lab.name("client"), "python", "-m", "cap.client", json.dumps(
        {"request": {"operation": "repo.read_metadata", "repository_id": 1001}})],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if lab.stats()["issued"] > before:
            break
        time.sleep(0.1)
    docker("kill", lab.name("broker"))
    pending.wait(timeout=60)
    lab.fault(issue="ok")
    lab.restart_broker()
    states = json.loads(lab.py("broker", "import json,sqlite3;c=sqlite3.connect('/vol/state/state.sqlite');"
                               "print(json.dumps([r[0] for r in c.execute('select state from grants')]))"))
    lab.check("crash_leaves_grant_unknown_not_open",
              "unknown" in states and not {"requested", "issued"} & set(states), states)
    lab.check("broker_serves_after_crash", allowed(lab.call()))

    # --- rollback and tamper drill ---
    lab.recovery("backup")
    used = {"jti": "replay-after-restore-0001"}
    lab.check("operation_after_backup_allowed", allowed(lab.call(claims=used)))
    lab.recovery("restore")
    lab.check("restored_old_state_quarantined", denied(lab.call(), "quarantine_state_mismatch"))
    lab.check("quarantine_persists_across_requests",
              all(denied(lab.call(claims=c), "quarantine_state_mismatch") for c in ({}, used, {})))
    lab.recovery("reconcile")
    lab.check("reconciled_state_rejects_consumed", denied(lab.call(claims=used), "replayed_assertion"))
    lab.check("reconciled_state_serves_fresh_requests", allowed(lab.call()))

    lab.recovery("checkpoint")
    audit = "p='/vol/audit/audit.jsonl';d=open(p).read();"
    lab.py("broker", audit + "open('/tmp/a','w').write(d);open(p,'w').write(''.join(d.splitlines(True)[:-3]))")
    lab.check("truncated_audit_quarantined", denied(lab.call(), "quarantine_checkpoint"))
    code, output = lab.recovery("reconcile")
    lab.check("reconcile_refuses_truncated_audit", code != 0 and output == {"refused": "quarantine_checkpoint"}, output)
    lab.py("broker", "open('/vol/audit/audit.jsonl','w').write(open('/tmp/a').read())")
    lab.py("broker", audit + "open(p,'w').write(d.replace('agent-a','agent-x',1))")
    lab.check("edited_audit_quarantined", denied(lab.call(), "audit_unverifiable"))
    lab.py("broker", "open('/vol/audit/audit.jsonl','w').write(open('/tmp/a').read())")
    reply = lab.call()
    lab.check("intact_audit_resumes", allowed(reply), reply)

    incident_scenarios(lab)
    recommendation_scenarios(lab)
    issue_scenarios(lab)

    # --- secret canaries across every observable output ---
    total = lab.stats()["issued"]
    corpus = "".join(lab.outputs)
    for part in ("broker", "provider", "bao"):
        logs = docker("logs", lab.name(part))
        corpus += logs.stdout + logs.stderr
    corpus += lab.py("broker", "print(open('/vol/audit/audit.jsonl').read());"
                     "print(open('/vol/state/state.sqlite','rb').read())")
    secrets = set(lab.tokens)
    secrets.add(lab.py("broker", "print(open('/vol/broker/bao-token').read())"))
    for held in ("backup-token", "incident-token", "unseal-share"):
        secrets.add(lab.tool([("operator", "ro")], "cap.registry_fixture", "secret", held).stdout.strip())
    lab.check("scan_corpus_is_not_empty", "accepted" in corpus and len(lab.tokens) == total >= 3, len(corpus))
    leaked = sum(value in corpus for value in secrets)
    lab.check("no_issued_token_or_custody_secret_in_outputs", not leaked and "PRIVATE KEY" not in corpus and "eyJ" not in corpus, leaked)


def custody_tool(lab, command, url="https://bao:8200", network="backend", writes=()):
    volumes = ("registry", "operator", "broker", "provider", "ledger", "control")
    mounts = [(v, "rw" if v in ("operator", *writes) else "ro") for v in volumes]
    result = lab.run("tool", [network], mounts, ["cap.custody", command], detach=False,
                     extra=("--env", f"BAO_URL={url}", "--env", "PROVIDER_URL=http://provider:8081"))
    lab.outputs.append(result.stdout + result.stderr)
    return json.loads(result.stdout or "{}")


def quarantine_restore(lab, command="restore"):
    """A fresh node on the quarantine network; the caller removes the container."""
    docker("rm", "--force", lab.name("bao-restore"), check=False)
    docker("volume", "rm", "--force", lab.name("restore"))
    docker("volume", "create", lab.name("restore"))
    lab.custody_node("bao-restore", "quarantine", "restore", lab.pki)
    time.sleep(3)  # The quarantine node has no peer to probe it from.
    return custody_tool(lab, command, "https://bao-restore:8200", "quarantine")


def incident_scenarios(lab):
    """A signing key is compromised after the last backup: contain, replace, refuse the old restore."""
    lab.check("drill_starts_healthy", allowed(lab.call()))
    lab.check("custody_backup_before_incident", custody_tool(lab, "snapshot").get("bytes", 0) > 0)

    declared = time.monotonic()
    lab.recovery("contain", "agent-a")
    lab.check("incident_containment_denies", denied(lab.call(), "principal_contained"))
    contained = round(time.monotonic() - declared, 1)
    lab.check("incident_containment_within_target", contained <= 60, contained)

    docker("stop", lab.name("broker"))  # Recovery must not need CAP.
    replaced = custody_tool(lab, "replace-key", writes=("provider", "ledger", "control"))
    lab.check("recovery_replaces_key_without_cap", replaced.get("replaced") is True, replaced)
    lab.check("retired_key_refused_by_provider", replaced.get("old_key_status") == 401, replaced)

    restore_started = time.monotonic()
    result = quarantine_restore(lab)
    lab.check("restore_from_before_incident_is_refused",
              result.get("verdict") == "compromised_key_restored", result)
    restored = round(time.monotonic() - restore_started, 1)
    lab.check("restore_verification_within_target", restored <= 1800, restored)

    saved = lab.tool([("ledger", "ro")], "cap.registry_fixture", "ledger").stdout
    for label, content, expected in (
            ("rolled_back", saved.splitlines(True)[0], "evidence_rolled_back"),
            ("unreadable", "{", "evidence_unavailable")):
        lab.tool([("ledger", "rw")], "cap.registry_fixture", "ledger-write", content)
        result = custody_tool(lab, "judge-restored", "https://bao-restore:8200", "quarantine")
        lab.check(f"restore_with_{label}_evidence_refused", result.get("verdict") == expected, result)
    lab.tool([("ledger", "rw")], "cap.registry_fixture", "ledger-write", saved)

    lab.check("custody_backup_after_replacement", custody_tool(lab, "snapshot").get("bytes", 0) > 0)
    result = quarantine_restore(lab)
    lab.check("restore_after_replacement_matches_current_key", result.get("verdict") == "key_current", result)
    docker("rm", "--force", lab.name("bao-restore"))

    lab.restart_broker()
    lab.check("containment_survives_recovery", denied(lab.call(), "principal_contained"))
    blocked = lab.py("broker", "open_error=None\ntry:\n open('/vol/control/containment.json','w')\n"
                     "except OSError:\n open_error='denied'\n"
                     "import os\nprint(open_error, os.path.exists('/vol/ledger/incidents.jsonl'))")
    lab.check("runtime_cannot_resume_itself", blocked == "denied False", blocked)
    lab.recovery("release", "agent-a")
    lab.check("scoped_resume_uses_replacement_key", allowed(lab.call()))
    print(f"INFO containment_seconds={contained} restore_verification_seconds={restored}", flush=True)


def custody_scenarios(lab):
    """Custody transport, seal dependency and an isolated restore of its backup."""
    tls = lab.py("broker", "\n".join([
        "import ssl", "from cap import custody as c", "from cap.common import request_json",
        "url='https://bao:8200/v1/sys/seal-status'",
        "def t(**kw):",
        "  try: return str(request_json('GET',kw.pop('u',url),**kw)[0])",
        "  except OSError: return 'refused'",
        "print(t(context=c.context()), t(context=ssl.create_default_context()), t(u='http://'+url[8:]))"]))
    lab.check("custody_tls_verified_only_with_its_ca", tls == "200 refused 400", tls)

    started = time.monotonic()
    taken = custody_tool(lab, "snapshot")
    lab.check("custody_backup_taken_with_snapshot_only_token", taken.get("bytes", 0) > 0, taken)
    create_network(lab.name("quarantine"), internal=True)
    for command in ("restore-corrupt", "restore"):
        result = quarantine_restore(lab, command)
        if command == "restore-corrupt":
            lab.check("custody_truncated_backup_refused", "refused" in result, result)
        else:
            seconds = round(time.monotonic() - started, 1)
            lab.check("custody_restore_recovers_the_same_key", result.get("key_matches") is True, result)
            lab.check("custody_restore_discards_temporary_root", result.get("temporary_root_valid") is False, result)
            # A backup brings back the authority it held, which is why restores stay quarantined.
            lab.check("custody_restore_revives_snapshot_tokens", result.get("snapshot_signer_token_valid") is True,
                      result)
            observed = lab.py("broker", "import socket\ntry:\n socket.create_connection(('bao-restore',8200),2);"
                              "print('open')\nexcept OSError:\n print('closed')")
            lab.check("custody_restored_node_unreachable_by_broker", observed == "closed", observed)
            print(f"INFO custody backup-to-verified-restore seconds={seconds}", flush=True)
        docker("rm", "--force", lab.name("bao-restore"))

    docker("stop", lab.name("bao"))
    lab.check("custody_outage_denies", denied(lab.call(), "custody_unavailable"))
    docker("start", lab.name("bao"))
    lab.wait_port("broker", "bao", 8200)
    lab.bootstrap("unseal")
    for _ in range(20):
        reply = lab.call()
        if allowed(reply):
            break
        time.sleep(0.5)
    lab.check("custody_returns_after_outage", allowed(reply), reply)


def contract_scenarios(lab):
    """What the provider may answer, and what the broker does about it."""
    for fault in ("omitted_scope", "extra_repository", "long_lived", "no_expiry", "wrong_types"):
        lab.fault(issue=fault)
        reply = lab.call()
        stats = lab.stats()
        lab.check(f"contract_{fault}_refused_and_revoked",
                  denied(reply, "provider_scope_mismatch") and reply["status"] == 502
                  and lab.py("broker", "import sqlite3;c=sqlite3.connect('/vol/state/state.sqlite');"
                             "print(c.execute('select state from grants where id=?',"
                             f"('{reply['body'].get('correlation_id')}',)).fetchone()[0])",
                             check=False) == "revoked_confirmed", (reply, stats["issued"], stats["revoked"]))
    lab.fault(issue="refused")
    before = lab.stats()
    reply = lab.call()
    after = lab.stats()
    lab.check("contract_refused_issuance_has_no_fallback_credential",
              denied(reply, "provider_refused") and after["issued"] == before["issued"]
              and after["revoke_attempts"] == before["revoke_attempts"], reply)
    lab.fault(issue="ok", revoke="flaky")
    before = lab.stats()["revoke_attempts"]
    reply = lab.call()
    lab.check("contract_transient_revocation_failure_retried",
              allowed(reply) and lab.stats()["revoke_attempts"] == before + 2, reply)
    lab.fault(revoke="fail")
    before = lab.stats()["revoke_attempts"]
    reply = lab.call()
    lab.check("contract_revocation_retries_are_bounded",
              reply["body"].get("grant_state") == "revocation_unconfirmed"
              and lab.stats()["revoke_attempts"] == before + 3, reply)
    lab.fault(revoke="lagging")
    reply = lab.call()
    lab.check("contract_revocation_propagation_delay_confirmed",
              allowed(reply) and reply["body"].get("grant_state") == "revoked_confirmed", reply)
    lab.fault(revoke="hanging")
    started = time.monotonic()
    reply = lab.call()
    elapsed = time.monotonic() - started
    lab.check("contract_hanging_confirmation_is_bounded_in_time",
              reply["body"].get("grant_state") == "revocation_unconfirmed" and elapsed < 10, (reply, elapsed))
    lab.fault(revoke="ineffective")
    reply = lab.call()
    lab.check("contract_token_still_accepted_is_never_confirmed",
              reply["body"].get("grant_state") == "revocation_unconfirmed", reply)
    lab.fault(revoke="ok")


def firewall_scenarios(lab):
    """Hostile payloads, hostile provider answers and floods."""
    read = '"operation": "repo.read_content", "repository_id": 1001'
    cases = {
        "duplicate_key": ('{"operation": "repo.read_content", "repository_id": 1002, "repository_id": 1001,'
                          ' "path": "README.md"}', "invalid_request"),
        "protected_ref_parameter": ('{%s, "path": "README.md", "ref": "main"}' % read, "invalid_request"),
        "caller_url": ('{%s, "path": "README.md", "url": "http://169.254.169.254/"}' % read, "invalid_request"),
        "encoded_traversal": ('{%s, "path": "%%2e%%2e/x"}' % read, "invalid_path"),
        "query_in_path": ('{%s, "path": "README.md?ref=x"}' % read, "invalid_path"),
        "absolute_path": ('{%s, "path": "//provider/x"}' % read, "invalid_path"),
        "oversized_body": ('{%s, "path": "%s"}' % (read, "a" * 20000), "payload_too_large"),
    }
    before = lab.stats()["issued"]
    for label, (raw, reason) in cases.items():
        reply = lab.call(raw=raw)
        lab.check(f"firewall_{label}_refused", denied(reply, reason), reply)
    lab.check("firewall_refusals_never_reached_provider", lab.stats()["issued"] == before)

    for fault in ("redirect", "huge"):
        lab.fault(read=fault)
        reply = lab.call()
        lab.check(f"firewall_provider_{fault}_refused",
                  denied(reply, "provider_read_failed") and lab.stats()["sink_hits"] == 0, reply)
    lab.fault(read="ok")

    records = "print(sum('rate_limited' in line for line in open('/vol/audit/audit.jsonl')))"
    before = lab.stats()["issued"]
    lab.recovery("rate", "0")
    replies = lab.call(repeat=8)
    lab.check("rate_limit_refuses_flood",
              all(r["status"] == 429 for r in replies) and lab.stats()["issued"] == before, replies)
    observed = lab.py("broker", records)
    lab.check("rate_limit_flood_costs_one_record", observed == "1", observed)
    lab.recovery("rate", "600")
    lab.check("rate_limit_lifted_by_operator", allowed(lab.call()))


def lifecycle_scenarios(lab):
    """Leases: one token per operation, and nothing called revoked without proof."""
    before = set(lab.stats() and lab.tokens)
    replies = [lab.call(), lab.call()]
    lab.stats()
    lab.check("no_token_is_cached_or_reused",
              all(allowed(r) for r in replies) and len(lab.tokens - before) == 2, len(lab.tokens - before))
    lab.fault(issue="no_expiry", revoke="fail")
    lab.call()
    lab.fault(issue="ok", revoke="ok")
    _, report = lab.recovery("leases")
    leases = report.get("leases", [])
    unproven = [l for l in leases if l["state"] in ("unknown", "revocation_unconfirmed")]
    lab.check("unproven_leases_are_pending_not_revoked",
              unproven and all(l["outcome"] in ("pending", "unbounded") for l in unproven), unproven)
    lab.check("unusable_provider_expiry_is_unbounded", any(l["outcome"] == "unbounded" for l in unproven), unproven)
    _, settled = lab.recovery("settle")
    lab.check("live_leases_are_not_settled_early", settled == {"settled": 0}, settled)
    later = lab.tool(lab.recovery_mounts("settle"), "cap.registry_fixture", "settle-later")
    _, after = lab.recovery("leases")
    outcomes = {l["id"]: l["outcome"] for l in after.get("leases", [])}
    bounded = [l["id"] for l in unproven if l["outcome"] == "pending"]
    lab.check("expired_leases_settle_as_unconfirmed",
              later.returncode == 0 and later.stdout.strip() == str(len(bounded)) and bounded
              and all(outcomes[i] == "expired_by_time" for i in bounded), (later.stdout, later.stderr[-300:]))
    lab.check("unbounded_leases_are_never_settled",
              any(o == "unbounded" for o in outcomes.values()), outcomes)
    lab.check("broker_serves_after_operator_settlement", allowed(lab.call()))


def recommendation_scenarios(lab):
    """tools/recommend.py on the audit a real broker wrote. The history is minutes old."""
    def recommend(*thresholds):
        with tempfile.TemporaryDirectory() as staging:
            files = {}
            for name, path in (("admin-audit", "/vol/admin/audit.jsonl"), ("audit", "/vol/audit/audit.jsonl")):
                files[name] = Path(staging) / name
                files[name].write_text(lab.py("broker", f"print(open('{path}').read())") + "\n")
            done = subprocess.run([sys.executable, str(LAB.parent / "tools" / "recommend.py"), *thresholds,
                                   *[a for name, path in files.items() for a in (f"--{name}", str(path))]],
                                  capture_output=True, text=True, timeout=60)
            return done.returncode, json.loads(done.stdout or "{}")

    code, report = recommend()
    lab.check("minutes_of_history_suggest_nothing",
              code == 0 and report.get("suggestions") == [] and report.get("status") == "insufficient_evidence",
              (code, report.get("status")))
    code, report = recommend("--min-days", "0", "--min-tasks", "1")
    by_identity = {(s["principal"], s.get("operation")) for s in report.get("suggestions", [])}
    lab.check("unused_grant_of_an_idle_identity_is_suggested",
              ("agent-b", "repo.read_metadata") in by_identity and ("agent-b", "repo.read_content") not in by_identity,
              sorted(by_identity, key=str))
    lab.check("an_operation_in_use_is_not_suggested",
              not {("agent-a", "repo.read_content"), ("agent-a", "repo.read_metadata")} & by_identity,
              sorted(by_identity, key=str))


def issue_scenarios(lab):
    """Issues: their own permission, only typed fields, never a pull request."""
    policy = json.loads(lab.tool([("registry", "ro")], "cap.registry_fixture", "policy-read").stdout)
    task = {"id": "task-issues", "principal": "agent-a", "project": "alpha", "environment": "lab",
            "operations": ["repo.list_issues", "repo.read_issue"], "repository_ids": [1001],
            "expires_at": int(time.time()) + 600, "max_operations": 10}
    reply, _ = lab.administer({"action": "grant_task", "task": task, "expected_version": policy["version"]})
    lab.check("issue_task_granted", "version" in reply, reply)

    def ask(operation="repo.list_issues", repository=1001, task="task-issues", **fields):
        return lab.call(task=task, request={"operation": operation, "repository_id": repository, **fields})

    reply = ask()
    lab.check("issues_listed_without_pull_requests",
              allowed(reply) and reply["body"]["result"] == {
                  "issues": [{"number": 1, "title": "synthetic issue 1"}], "truncated": False}
              and reply["body"]["grant_state"] == "revoked_confirmed", reply)
    scope = lab.stats()["last_scope"]
    lab.check("issues_token_has_no_content_permission",
              scope == {"repository_ids": [1001], "permissions": {"issues": "read", "metadata": "read"}}, scope)
    reply = ask("repo.read_issue", number=1)
    lab.check("one_issue_returns_only_typed_fields",
              allowed(reply) and set(reply["body"]["result"]) == {"number", "title", "state", "body", "truncated"}
              and "ghs_" not in json.dumps(reply), reply)
    reply = ask("repo.read_issue", number=2)
    lab.check("pull_request_is_not_an_issue", denied(reply, "not_an_issue"), reply)
    reply = ask(repository=1002)
    lab.check("issues_of_another_repository_denied", denied(reply, "repository_not_granted"), reply)
    reply = ask(task="task-read")
    lab.check("content_task_cannot_read_issues", denied(reply, "operation_not_granted"), reply)


def policy_scenarios(lab):
    """Who may change authority, and what a change can never do."""
    version = 1

    def task(name, **changes):
        return dict({"id": name, "principal": "agent-a", "project": "alpha", "environment": "lab",
                     "operations": ["repo.read_metadata"], "repository_ids": [1001],
                     "expires_at": int(time.time()) + 600, "max_operations": 5}, **changes)

    def grant(value, **kwargs):
        return lab.administer({"action": "grant_task", "task": value, "expected_version": version}, **kwargs)[0]

    def use(name):
        return lab.call(task=name, operation="repo.read_metadata")

    lab.check("ungranted_task_denied", denied(use("task-granted"), "unknown_task"))
    reply = grant(task("task-granted"), key="/vol/client/agent-a.pem", subject="operator")
    lab.check("workload_cannot_grant_itself", reply == {"refused": "bad_signature"}, reply)
    for label, value, reason in (
            ("another_project", task("task-x", project="beta"), "unknown_principal"),
            ("unenrolled_principal", task("task-x", principal="agent-z"), "unknown_principal"),
            ("unknown_operation", task("task-x", operations=["repo.write_content"]), "invalid_change"),
            ("wildcard_resource", task("task-x", repository_ids=["*"]), "invalid_change"),
            ("unbounded_expiry", task("task-x", expires_at=2**40), "invalid_change"),
            ("extra_field", task("task-x", permissions={"contents": "write"}), "invalid_change"),
            ("reused_id", task("task-read"), "task_exists")):
        reply = grant(value)
        lab.check(f"grant_{label}_refused", reply == {"refused": reason}, reply)
    reply = grant(task("task-granted"))
    lab.check("administrator_grant_applies_without_restart",
              reply == {"version": 2} and allowed(use("task-granted")), reply)
    granted = lab.tool([("registry", "ro")], "cap.registry_fixture", "policy-read").stdout
    reply, _ = lab.administer({"action": "revoke_task", "task_id": "task-granted", "expected_version": 2})
    lab.check("revoked_task_denied", reply == {"version": 3} and denied(use("task-granted"), "task_revoked"), reply)
    revoked = lab.tool([("registry", "ro")], "cap.registry_fixture", "policy-read").stdout

    for label, content, reason in (
            ("rollback", granted, "policy_rollback"),
            ("hand_edit", revoked.replace('"revoked": true', '"revoked": false'), "policy_uncommitted"),
            ("unknown_field", revoked.replace('"version": 3', '"version": 3, "allow_all": true'), "policy_unavailable"),
            ("corrupt", "{", "policy_unavailable")):
        lab.tool([("registry", "rw")], "cap.registry_fixture", "policy-write", content)
        reply = use("task-granted")
        lab.check(f"policy_{label}_denies", denied(reply, reason), reply)
    repaired = lab.tool([("registry", "rw"), ("admin", "rw")], "cap.registry", "recommit-policy").stdout
    lab.check("policy_recommit_restores_committed",
              json.loads(repaired or "{}") == {"version": 3} and allowed(lab.call()), repaired)

    # A provider refusal never leads to a second, wider request.
    lab.fault(read="forbidden")
    before = lab.stats()["issued"]
    reply = lab.call()
    stats = lab.stats()
    lab.check("provider_403_is_not_escalated",
              denied(reply, "provider_read_failed") and stats["issued"] == before + 1
              and stats["last_scope"]["permissions"] == {"contents": "read", "metadata": "read"}, (reply, stats))
    lab.fault(read="ok")


def identity_scenarios(lab):
    before = lab.stats()["issued"]
    cases = {
        "mtls_no_client_certificate_refused": (lab.call(cert=None), "tls_refused"),
        "mtls_untrusted_authority_refused": (lab.call(cert="untrusted"), "tls_refused"),
        "mtls_stolen_assertion_wrong_certificate": (lab.call(cert="agent-b", bound_to="agent-a"),
                                                    "sender_binding_mismatch"),
        "mtls_certificate_of_another_identity": (lab.call(cert="agent-b"), "certificate_identity_mismatch"),
        "mtls_forwarded_certificate_header_ignored": (lab.call(
            cert="rogue", bound_to="agent-a", headers={"X-Client-Cert": "agent-a"}), "sender_binding_mismatch"),
        "identity_cross_environment": (lab.call(**{"as": "agent-s"}), "task_not_delegated"),
        "identity_not_enrolled_yet": (lab.call(task="task-new", key="agent-new", claims={"sub": "agent-new"}),
                                      "unknown_identity"),
    }
    for label, (reply, reason) in cases.items():
        ok = reply["body"].get("reason") == reason and reply["status"] != 200
        lab.check(label, ok, reply)
    lab.check("identity_denials_never_reached_provider", lab.stats()["issued"] == before)

    enroll = {"action": "enroll", "issuer": "cap-lab-enrollment", "subject": "agent-new", "project": "alpha",
              "environment": "lab", "public_key": lab.public_key("agent-new"), "expected_version": 1}
    reply, _ = lab.administer(enroll, key="/vol/client/agent-a.pem", subject="operator")
    lab.check("admin_workload_key_cannot_enroll", reply == {"refused": "bad_signature"}, reply)
    reply, _ = lab.administer(enroll, key="/vol/client/agent-new.pem", subject="agent-new")
    lab.check("admin_self_enrollment_refused", reply == {"refused": "unknown_identity"}, reply)
    reply, token = lab.administer(enroll)
    lab.check("admin_enrolls_new_identity", reply == {"version": 2}, reply)
    reply, _ = lab.administer(enroll, token=token)
    lab.check("admin_assertion_replay_refused", reply == {"refused": "replayed_assertion"}, reply)
    reply, _ = lab.administer(enroll)
    lab.check("admin_stale_version_refused", reply == {"refused": "stale_version"}, reply)
    # The new identity has no certificate yet, so enrollment alone grants nothing.
    reply = lab.call(task="task-new", key="agent-new", claims={"sub": "agent-new"})
    lab.check("enrollment_without_certificate_denied", denied(reply, "certificate_identity_mismatch"), reply)
    saved = lab.tool([("registry", "ro")], "cap.registry_fixture", "read").stdout

    rotate = {"action": "add_key", "issuer": "cap-lab-enrollment", "subject": "agent-a",
              "public_key": lab.public_key("agent-a-next"), "overlap_seconds": 3600, "expected_version": 2}
    truncated = "-----BEGIN PUBLIC KEY-----\nMCowBQYDK2Vw\n-----END PUBLIC KEY-----\n"
    other_type = lab.py("client", "from cryptography.hazmat.primitives.asymmetric import ec;"
                        "from cryptography.hazmat.primitives import serialization as s;"
                        "print(ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes("
                        "s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo).decode())") + "\n"
    for label, public in (("truncated", truncated), ("wrong_type", other_type)):
        reply, _ = lab.administer(dict(rotate, public_key=public, overlap_seconds=0))
        lab.check(f"rotation_{label}_key_refused_and_old_key_kept",
                  reply == {"refused": "invalid_change"} and allowed(lab.call()), reply)
    reply, _ = lab.administer(rotate)
    lab.check("rotation_overlap_accepts_old_and_new",
              reply == {"version": 3} and allowed(lab.call()) and allowed(lab.call(key="agent-a-next")), reply)
    lab.administer(dict(rotate, public_key=lab.public_key("agent-new"), overlap_seconds=0, expected_version=3))
    lab.check("rotation_retired_keys_denied",
              denied(lab.call(), "bad_signature") and denied(lab.call(key="agent-a-next"), "bad_signature"))
    lab.check("rotation_newest_key_allowed", allowed(lab.call(key="agent-new")))
    # Restore agent-a's original key so later scenarios use it.
    original = json.loads(saved)["bindings"][0]["keys"][0]["public_key"]
    lab.administer(dict(rotate, public_key=original, overlap_seconds=0, expected_version=4))
    lab.check("rotation_back_allowed", allowed(lab.call()))

    change = {"action": "add_key", "issuer": "cap-lab-enrollment", "subject": "agent-b",
              "public_key": lab.public_key("agent-a-next"), "overlap_seconds": 3600, "expected_version": 5}
    raw = json.dumps(change)
    token = lab.tool([("adminkey", "ro")], "cap.registry", "sign", "/vol/adminkey/admin.pem",
                     "cap-lab-administration", "operator", raw).stdout.strip()
    replies = [json.loads(line) for line in lab.tool(
        [("registry", "rw"), ("admin", "rw")], "cap.registry_fixture", "race", token, raw).stdout.splitlines()]
    lab.check("concurrent_admin_changes_apply_once", sum("version" in r for r in replies) == 1, replies)

    disable = {"action": "disable", "issuer": "cap-lab-enrollment", "subject": "agent-b", "expected_version": 6}
    lab.check("enabled_identity_reaches_policy", allowed(lab.call(task="task-beta", **{"as": "agent-b"})))
    # A rolled back registry must not become authoritative through a later administrator change.
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", saved)
    reply, _ = lab.administer({"action": "disable", "issuer": "cap-lab-enrollment", "subject": "agent-s",
                               "expected_version": 2})
    lab.check("admin_refuses_to_build_on_rolled_back_registry", reply == {"refused": "registry_rollback"}, reply)
    repaired = lab.tool([("registry", "rw"), ("admin", "rw")], "cap.registry", "recommit").stdout
    lab.check("recommit_restores_committed_registry",
              json.loads(repaired or "{}") == {"version": 6} and allowed(lab.call()), repaired)

    before_disable = lab.tool([("registry", "ro")], "cap.registry_fixture", "read").stdout
    lab.administer(disable)
    disabled = lab.tool([("registry", "ro")], "cap.registry_fixture", "read").stdout
    # Restored before the broker ever observed the disable.
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", before_disable)
    reply = lab.call(task="task-beta", **{"as": "agent-b"})
    lab.check("disable_cannot_be_undone_by_unseen_rollback", denied(reply, "registry_rollback"), reply)
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", disabled.replace('"enabled": false', '"enabled": true'))
    reply = lab.call(task="task-beta", **{"as": "agent-b"})
    lab.check("registry_edit_without_administrator_denied", denied(reply, "registry_uncommitted"), reply)
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", disabled)
    reply = lab.call(task="task-beta", **{"as": "agent-b"})
    lab.check("disabled_identity_denied_without_restart", denied(reply, "identity_disabled"), reply)

    current = lab.tool([("registry", "ro")], "cap.registry_fixture", "read").stdout
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", saved)
    lab.check("registry_rollback_denied", denied(lab.call(), "registry_rollback"))
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", "{")
    lab.check("registry_corrupt_denied", denied(lab.call(), "registry_unavailable"))
    lab.tool([("registry", "rw")], "cap.registry_fixture", "write", current)
    lab.check("registry_restored_serves", allowed(lab.call()))

    docker("restart", lab.name("broker"))
    lab.wait_port("client", "broker", 8080)
    used = {"jti": "replay-across-restart-0001"}
    first = lab.call(claims=used)
    docker("restart", lab.name("broker"))
    lab.wait_port("client", "broker", 8080)
    lab.check("replay_state_survives_restart",
              allowed(first) and denied(lab.call(claims=used), "replayed_assertion"), first)


def revision():
    def git(*args):
        return subprocess.run(("git", "-C", str(LAB)) + args, capture_output=True, text=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="write the JSON report to this file")
    args = parser.parse_args()
    lab = Lab()
    error = None
    try:
        lab.up()
        scenarios(lab)
    except Exception as failure:  # Report, then clean up.
        error = f"{type(failure).__name__}: {failure}"
        print("ERROR", error, flush=True)
        for part in ("broker", "bao", "provider"):
            print(part, docker("logs", "--tail", "15", lab.name(part), check=False), flush=True)
    finally:
        lab.down()
    failed = [k for k, v in lab.checks.items() if v != "PASS"]
    report = {"revision": revision(), "custody_image": BAO_IMAGE,
              "status": "FAIL" if failed or error else "PASS", "error": error,
              "passed": len(lab.checks) - len(failed), "failed": failed,
              "checks": lab.checks, "not_tested": NOT_TESTED}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("revision", "status", "passed", "failed", "error")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
