"""Versioned identity registry, changed only by a separately authenticated administrator."""
import fcntl
import hashlib
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import identity, policy
from .audit import AuditLog
from .common import Deny, load_json

REGISTRY = "/vol/registry/registry.json"
POLICY = "/vol/registry/policy.json"
ADMINS = "/vol/admin/admins.json"
ADMIN_AUDIT = "/vol/admin/audit.jsonl"
AUDIENCE = "cap-lab-registrar"
TOKEN_TYPE = "cap-admin+jwt"
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")


def load(path=REGISTRY):
    try:
        registry = load_json(path)
        if type(registry["version"]) is not int or not isinstance(registry["bindings"], list):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        raise Deny("registry_unavailable", 503) from None
    return registry


def serialize(registry):
    return json.dumps(registry, sort_keys=True)


def digest(registry):
    return hashlib.sha256(serialize(registry).encode()).hexdigest()


def load_policy(path=POLICY):
    try:
        document = load_json(path)
    except (OSError, ValueError):
        raise Deny("policy_unavailable", 503) from None
    return policy.validate(document)


def last_commit(audit_path, kind="registry"):
    commits = [e for e in AuditLog(audit_path).entries() if e["event"] == kind + "_change"]
    if not commits:
        raise Deny(kind + "_unavailable", 503)
    return commits[-1]


def require_committed(document, audit_path=ADMIN_AUDIT, kind="registry"):
    """Only what the administrator last committed is usable, whatever a reader saw before."""
    committed = last_commit(audit_path, kind)
    if document["version"] < committed["version"]:
        raise Deny(kind + "_rollback", 503)
    if (document["version"], digest(document)) != (committed["version"], committed["digest"]):
        raise Deny(kind + "_uncommitted", 503)


def write(registry, path=REGISTRY):
    temporary = Path(path + ".tmp")
    temporary.write_text(serialize(registry), encoding="utf-8")
    temporary.chmod(0o600)
    os.replace(temporary, path)


def key_entry(public_key):
    # Parsed before commit: an unusable key must never retire a working one.
    try:
        parsed = serialization.load_pem_public_key(public_key.encode())
    except Exception:
        raise Deny("invalid_change", 400) from None
    if not isinstance(parsed, Ed25519PublicKey):
        raise Deny("invalid_change", 400)
    return {"public_key": public_key, "not_after": None}


def apply_change(registry, change):
    """Return the next registry. Pure: every rule about what may change lives here."""
    if change.get("expected_version") != registry["version"]:
        raise Deny("stale_version", 409)
    bindings = [dict(b, keys=list(b["keys"])) for b in registry["bindings"]]
    action, subject = change.get("action"), change.get("subject")
    found = [b for b in bindings if b["subject"] == subject and b["issuer"] == change.get("issuer")]
    if action == "enroll":
        fields = [change.get(k) for k in ("subject", "project", "environment")]
        if not all(isinstance(f, str) and _NAME.fullmatch(f) for f in fields):
            raise Deny("invalid_change", 400)
        san = f"spiffe://cap-lab/{fields[1]}/{fields[2]}/{fields[0]}"
        if found or any(b["san"] == san for b in bindings):
            raise Deny("already_enrolled", 409)
        bindings.append({"issuer": change.get("issuer"), "subject": subject, "project": fields[1],
                         "environment": fields[2], "san": san, "keys": [key_entry(change.get("public_key"))],
                         "enabled": True})
    elif len(found) != 1:
        raise Deny("unknown_binding", 404)
    elif action == "disable":
        found[0]["enabled"] = False
    elif action == "add_key":
        # Rotation: earlier keys stay valid only for the requested overlap.
        overlap = change.get("overlap_seconds")
        if type(overlap) is not int or not 0 <= overlap <= 3600:
            raise Deny("invalid_change", 400)
        limit = int(time.time()) + overlap
        found[0]["keys"] = [dict(k, not_after=min(limit, k["not_after"] or limit)) for k in found[0]["keys"]]
        found[0]["keys"].append(key_entry(change.get("public_key")))
    else:
        raise Deny("unknown_action", 400)
    return {"version": registry["version"] + 1, "bindings": bindings}


def recommit(path=REGISTRY, audit_path=ADMIN_AUDIT, kind="registry"):
    """Rewrite the file from the last committed snapshot. It can only restore what was authorized."""
    with open(audit_path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        committed = last_commit(audit_path, kind)[kind]
        write(committed, path)
        return committed["version"]


def register(token, raw, registry_path=REGISTRY, admins_path=ADMINS, audit_path=ADMIN_AUDIT,
             policy_path=POLICY):
    """Authenticate the administrator, then apply one change."""
    # Replay check, version check, audit append and replacement are one section across processes.
    with open(audit_path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _register(token, raw, registry_path, admins_path, audit_path, policy_path)


def _register(token, raw, registry_path, admins_path, audit_path, policy_path):
    audit = AuditLog(audit_path)
    admins = load_json(admins_path)["admins"]
    admin, claims = identity.verify_assertion(token, raw, admins, AUDIENCE, TOKEN_TYPE)
    if any(e.get("jti") == claims["jti"] for e in audit.entries()):
        raise Deny("replayed_assertion", 409)
    change = json.loads(raw)
    identities = load(registry_path)
    require_committed(identities, audit_path)  # Never build on a restored or edited file.
    if change.get("action") in ("grant_task", "revoke_task"):
        kind, path = "policy", policy_path
        current = load_policy(path)
        require_committed(current, audit_path, kind)
        updated = policy.apply_change(current, change, identities["bindings"], time.time())
        subject = change.get("task_id") or change["task"]["id"]
    else:
        kind, path = "registry", registry_path
        updated = apply_change(identities, change)
        subject = change["subject"]
    # Intent is durable before the file changes; a failed audit write changes nothing.
    audit.append({"event": kind + "_change", "id": uuid.uuid4().hex, "admin": admin["subject"],
                  "jti": claims["jti"], "action": change["action"], "subject": subject,
                  "version": updated["version"], "digest": digest(updated), kind: updated})
    write(updated, path)
    return updated["version"]


def sign(key_path, issuer, subject, raw, now=None):
    """Used by the administrator's own tool; the private key never reaches the registrar."""
    now = int(now or time.time())
    claims = {"iss": issuer, "sub": subject, "aud": AUDIENCE, "iat": now, "exp": now + 60,
              "jti": uuid.uuid4().hex, "req": identity.hashlib.sha256(raw).hexdigest()}
    return jwt.encode(claims, Path(key_path).read_bytes(), algorithm="EdDSA", headers={"typ": TOKEN_TYPE})


def main(argv):
    if argv[0] == "sign":
        print(sign(argv[1], argv[2], argv[3], argv[4].encode()))
    elif argv[0] == "apply":
        try:
            print(json.dumps({"version": register(argv[1], argv[2].encode())}))
        except Deny as denial:
            print(json.dumps({"refused": denial.reason}))
    elif argv[0] == "recommit":
        print(json.dumps({"version": recommit()}))
    elif argv[0] == "recommit-policy":
        print(json.dumps({"version": recommit(POLICY, kind="policy")}))
    else:
        raise SystemExit("unknown command")


if __name__ == "__main__":
    main(sys.argv[1:])
