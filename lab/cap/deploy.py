"""Enrollment for a persistent single-machine instance: one agent, one administrator, no tasks."""
import datetime
import json
import os
import sys
import time
from pathlib import Path

from . import custody, pilot, policy, registry
from .common import Deny
from .audit import AuditLog
from .bootstrap import (ADMIN_ISSUER, BAO, ISSUER, SIGNER_POLICY, bao, certificate_authority, import_key,
                        keypair, wait_for_bao, write)
from .issuer import Provider, Signer
from .registry import digest, load_policy, serialize
from .state import State

LIFETIME = datetime.timedelta(days=365)
# The longest period the server allows by default. An instance left off longer must be restored or re-created.
PERIOD = "768h"
RENEW_POLICY = SIGNER_POLICY + 'path "auth/token/renew-self" { capabilities = ["update"] }\n'
SECRET_READ = 'path "kv/data/projects/*" { capabilities = ["read"] }\n'
# The owner's tool writes and removes values and lists names. It has no read on the values.
SECRET_WRITE = '''path "kv/data/projects/*" { capabilities = ["create", "update"] }
path "kv/metadata/projects/*" { capabilities = ["list", "delete"] }
'''
AGENT = {"subject": "agent", "project": "local", "environment": "live"}


def identities(remote):
    from cryptography import x509

    authority, issue = certificate_authority(LIFETIME)
    write("/vol/registry/ca.crt", authority)
    write("/vol/client/ca.crt", authority)
    certificate, key = issue("broker", x509.DNSName("broker"), x509.ExtendedKeyUsageOID.SERVER_AUTH)
    write("/vol/broker/tls.crt", certificate)
    write("/vol/broker/tls.key", key)
    san = "spiffe://cap/{project}/{environment}/{subject}".format(**AGENT)
    certificate, key = issue("agent", x509.UniformResourceIdentifier(san), x509.ExtendedKeyUsageOID.CLIENT_AUTH)
    write("/vol/client/agent.crt", certificate)
    write("/vol/client/agent.tls-key", key)
    private, public = keypair()
    write("/vol/client/agent.pem", private)
    registry = {"version": 1, "bindings": [dict(AGENT, issuer=ISSUER, san=san, enabled=True,
                                                keys=[{"public_key": public, "not_after": None}])]}
    write("/vol/registry/registry.json", serialize(registry))
    if remote:  # A second workload, for a client on another machine. No task names it until the owner grants one.
        san = "spiffe://cap/{project}/{environment}/remote".format(**AGENT)
        certificate, key = issue("remote", x509.UniformResourceIdentifier(san), x509.ExtendedKeyUsageOID.CLIENT_AUTH)
        write("/vol/client/remote.crt", certificate)
        write("/vol/client/remote.tls-key", key)
        private, public = keypair()
        write("/vol/client/remote.pem", private)
        registry["bindings"].append(dict(AGENT, subject="remote", issuer=ISSUER, san=san, enabled=True,
                                         keys=[{"public_key": public, "not_after": None}]))
        write("/vol/registry/registry.json", serialize(registry))
    private, public = keypair()
    write("/vol/adminkey/admin.pem", private)
    write("/vol/admin/admins.json", json.dumps({"admins": [
        {"issuer": ADMIN_ISSUER, "subject": "owner", "keys": [{"public_key": public, "not_after": None}]}]}))
    write("/vol/admin/audit.jsonl", "")
    rules = {"version": 1, "tasks": []}
    write("/vol/registry/policy.json", serialize(rules))
    for kind, document in (("registry", registry), ("policy", rules)):
        AuditLog("/vol/admin/audit.jsonl").append({"event": kind + "_change", "admin": "enrollment", "jti": "-",
                                                  "version": 1, "digest": digest(document), kind: document})


def enroll(pem=None):
    """Prints the unseal share once, as the only line of output, and never stores it."""
    config = json.loads(os.environ["CAP_PROVIDER_CONFIG"])
    config.setdefault("positive_repository_id", min(int(k) for k in config["repositories"]))
    if not config.get("pilot"):  # The emulator. A real App delivers tokens only when the owner asks at init.
        config["token_delivery"] = True
    write(custody.CA, os.environ["CAP_CUSTODY_CA"])
    wait_for_bao()
    init = bao("PUT", "sys/init", {"secret_shares": 1, "secret_threshold": 1})
    share, root = init["keys_base64"][0], init["root_token"]
    bao("PUT", "sys/unseal", {"key": share})
    for _ in range(60):
        if custody.call("GET", BAO + "/v1/sys/health")[0] == 200:
            break
        time.sleep(0.5)
    bao("POST", "sys/mounts/transit", {"type": "transit"}, root)
    if pem:
        expected = import_key(root, pem)
    else:
        bao("POST", "transit/keys/cap-app", {"type": "rsa-2048", "exportable": False}, root)
    key = bao("GET", "transit/keys/cap-app", token=root)["data"]["keys"]["1"]["public_key"]
    if pem and key.strip() != expected.strip():
        raise SystemExit("deploy: imported key does not match the supplied key")
    write("/vol/registry/provider.json", json.dumps(config))
    write("/vol/provider/app-public.pem", key)
    write(custody.LEDGER, "")
    custody.note({"event": "key_baseline", "public_key": key})
    signer_policy = RENEW_POLICY
    if not config.get("pilot"):  # The pilot is read-only GitHub; it has no secret store.
        bao("POST", "sys/mounts/kv", {"type": "kv", "options": {"version": "2"}}, root)
        bao("PUT", "sys/policies/acl/cap-secret-writer", {"policy": SECRET_WRITE}, root)
        writer = bao("POST", "auth/token/create-orphan",
                     {"policies": ["cap-secret-writer"], "no_default_policy": True, "period": PERIOD,
                      "renewable": True}, root)["auth"]
        write("/vol/operator/secret-writer-token", writer["client_token"])
        write("/vol/registry/secret-writer-accessor", writer["accessor"])
        signer_policy += SECRET_READ + ('path "auth/token/renew-accessor" {\n  capabilities = ["update"]\n'
                                        '  allowed_parameters = { "accessor" = ["%s"] }\n}\n' % writer["accessor"])
    bao("PUT", "sys/policies/acl/cap-signer", {"policy": signer_policy}, root)
    write("/vol/broker/bao-token", bao(
        "POST", "auth/token/create-orphan",
        {"policies": ["cap-signer"], "no_default_policy": True, "period": PERIOD, "renewable": True},
        root)["auth"]["client_token"])
    bao("POST", "auth/token/revoke-self", token=root)
    identities(remote=not config.get("pilot"))
    write("/vol/control/containment.json", json.dumps({"disabled_principals": []}))
    write("/vol/control/checkpoint", "0 -")
    write("/vol/audit/audit.jsonl", "")
    State("/vol/state/state.sqlite", AuditLog("/vol/audit/audit.jsonl"), "/vol/control/checkpoint").create()
    print(share)


def verify_app():
    """Ask the provider what the App can really reach, and refuse anything outside the pilot."""
    config = json.loads(Path("/vol/registry/provider.json").read_text())
    provider = Provider(os.environ["PROVIDER_URL"], config)
    signer = Signer(BAO, Path("/vol/broker/bao-token").read_text().strip(), config["app_id"], custody.context())
    app = signer.app_jwt()
    status, installation = provider.installation(app)
    if status != 200:
        raise SystemExit(f"deploy: the provider refused the App ({status}); check the ids and the key")
    status, issued = provider._call("POST", f"/app/installations/{provider.installation_id}/access_tokens", app,
                                    {"permissions": {"metadata": "read"}})
    if status != 201:
        raise SystemExit(f"deploy: the provider issued no token ({status})")
    try:
        status, listed = provider._call("GET", "/installation/repositories?per_page=100", issued["token"])
    finally:
        provider.revoke(issued["token"])
    if status != 200:
        raise SystemExit(f"deploy: the installed repositories could not be listed ({status})")
    installed = {r["id"]: r["full_name"] for r in listed["repositories"]}
    if listed["total_count"] != len(installed):
        installed = {}
    problem = pilot.scope_problem(installation, installed, provider.repositories)
    if problem:
        raise SystemExit("deploy: " + problem)
    print("app within the pilot")


SHOWN = ("ts", "event", "task", "operation", "repository_id", "project", "names", "state", "reason",
         "correlation", "grant_id")


def used_by_task(entries):
    used = {}
    for entry in entries:
        if entry["event"] == "accepted":
            used[entry["task"]] = used.get(entry["task"], 0) + 1
    return used


def overview():
    """Metadata for the operator: no key, share, token or file content is ever in these sources' fields."""
    config = json.loads(Path("/vol/registry/provider.json").read_text())
    entries = AuditLog("/vol/audit/audit.jsonl").entries()
    used = used_by_task(entries)
    print(json.dumps({
        "repositories": config["repositories"],
        "tasks": [dict(task, used=used.get(task["id"], 0)) for task in load_policy()["tasks"]],
        "events": [{k: e[k] for k in SHOWN if k in e} for e in entries[-50:]]}))


def simulate(question):
    """What the current policy would answer the enrolled agent. Nothing is recorded or issued."""
    try:
        bindings = [b for b in registry.load()["bindings"] if b["subject"] == "agent" and b["enabled"]]
        if len(bindings) != 1:
            raise Deny("unknown_principal")
        if "agent" in json.loads(Path("/vol/control/containment.json").read_text())["disabled_principals"]:
            raise Deny("principal_contained")
        request = policy.parse_request(question["request"])
        used = policy.used(load_policy(), question["task"], AuditLog("/vol/audit/audit.jsonl").entries(), time.time())
        policy.authorize(load_policy(), bindings[0], question["task"], request, used, time.time())
        print(json.dumps({"decision": "allow"}))
    except Deny as denial:
        print(json.dumps({"decision": "deny", "reason": denial.reason}))


def unseal(share):
    wait_for_bao()
    for _ in range(60):
        status, body = custody.call("PUT", BAO + "/v1/sys/unseal", {"key": share})
        if status == 400:
            raise SystemExit("deploy: the unseal share was refused")
        if status == 200 and custody.call("GET", BAO + "/v1/sys/health")[0] == 200:
            return print("unsealed")
        time.sleep(0.5)
    raise SystemExit("deploy: custody did not become active")


if __name__ == "__main__":
    command = sys.argv[1]
    if command in ("enroll", "enroll-import"):
        enroll(sys.stdin.buffer.read() if command == "enroll-import" else None)
    elif command == "verify-app":
        verify_app()
    elif command == "remote-identity":
        files = {"ca": "/vol/registry/ca.crt", "cert": "/vol/client/remote.crt",
                 "tls_key": "/vol/client/remote.tls-key", "signing_key": "/vol/client/remote.pem"}
        if not all(Path(f).exists() for f in files.values()):
            raise SystemExit("deploy: this instance has no remote client identity")
        print(json.dumps({name: Path(path).read_text() for name, path in files.items()}))
    elif command == "provider-config":
        print(Path("/vol/registry/provider.json").read_text())
    elif command == "unseal":
        unseal(sys.stdin.read().strip())
    elif command == "overview":
        overview()
    elif command == "simulate":
        simulate(json.load(sys.stdin))
    elif command == "policy-version":
        print(load_policy()["version"])
    else:
        raise SystemExit("unknown command")
