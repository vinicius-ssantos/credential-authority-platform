"""One-shot lab enrollment: synthetic identities, custody key and least-privilege signer token."""
import base64
import json
import os
import secrets
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.keywrap import aes_key_wrap_with_padding

from .audit import AuditLog
from .common import request_json
from .issuer import LAB_CONFIG
from .state import State

BAO = "http://bao:8200"
ISSUER = "cap-lab-enrollment"
SIGNER_POLICY = 'path "transit/sign/cap-app/sha2-256" { capabilities = ["update"] }\n'


def bao(method, path, body=None, token=None, expect=(200, 204)):
    status, response = request_json(method, BAO + "/v1/" + path, body,
                            {"X-Vault-Token": token} if token else {}, timeout=15)
    if status not in expect:
        raise SystemExit(f"bootstrap: {method} {path} returned {status}")
    return response


def keypair():
    key = Ed25519PrivateKey.generate()
    pem = serialization.Encoding.PEM
    return (key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()),
            key.public_key().public_bytes(pem, serialization.PublicFormat.SubjectPublicKeyInfo).decode())


def write(path, data):
    Path(path).write_bytes(data.encode() if isinstance(data, str) else data)
    Path(path).chmod(0o600)


def wait_for_bao():
    for _ in range(60):
        try:
            request_json("GET", BAO + "/v1/sys/seal-status")
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit("bootstrap: custody not reachable")


def unseal():
    share = Path("/vol/operator/unseal-share").read_text()
    bao("PUT", "sys/unseal", {"key": share})


def import_key(root, pem):
    """Wrap an existing RSA key for custody (transit BYOK). Plaintext stays in this one-shot process."""
    private = serialization.load_pem_private_key(pem, password=None)
    if not isinstance(private, rsa.RSAPrivateKey) or private.key_size != 2048:
        raise SystemExit("bootstrap: expected a 2048-bit RSA private key")
    wrapping = serialization.load_pem_public_key(
        bao("GET", "transit/wrapping_key", token=root)["data"]["public_key"].encode())
    ephemeral = secrets.token_bytes(32)
    der = private.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    oaep = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    blob = wrapping.encrypt(ephemeral, oaep) + aes_key_wrap_with_padding(ephemeral, der)
    bao("POST", "transit/keys/cap-app/import",
        {"type": "rsa-2048", "hash_function": "SHA256", "exportable": False,
         "ciphertext": base64.b64encode(blob).decode()}, root)
    return private.public_key().public_bytes(serialization.Encoding.PEM,
                                             serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def enroll(pem=None):
    config = json.loads(os.environ.get("CAP_PROVIDER_CONFIG") or json.dumps(LAB_CONFIG))
    positive = config.setdefault("positive_repository_id", min(int(k) for k in config["repositories"]))
    wait_for_bao()
    init = bao("PUT", "sys/init", {"secret_shares": 1, "secret_threshold": 1})
    write("/vol/operator/unseal-share", init["keys_base64"][0])
    unseal()
    root = init["root_token"]
    for _ in range(60):  # A fresh raft node needs a moment to become active.
        if request_json("GET", BAO + "/v1/sys/health")[0] == 200:
            break
        time.sleep(0.5)
    bao("POST", "sys/mounts/transit", {"type": "transit"}, root)
    if pem:
        expected = import_key(root, pem)
    else:
        bao("POST", "transit/keys/cap-app", {"type": "rsa-2048", "exportable": False}, root)
    key = bao("GET", "transit/keys/cap-app", token=root)["data"]["keys"]["1"]["public_key"]
    if pem and key.strip() != expected.strip():
        raise SystemExit("bootstrap: imported key does not match the supplied key")
    write("/vol/registry/provider.json", json.dumps(config))
    write("/vol/provider/app-public.pem", key)
    bao("PUT", "sys/policies/acl/cap-signer", {"policy": SIGNER_POLICY}, root)
    signer = bao("POST", "auth/token/create-orphan",
                 {"policies": ["cap-signer"], "no_default_policy": True, "ttl": "1h", "renewable": False},
                 root)["auth"]["client_token"]
    write("/vol/broker/bao-token", signer)
    bao("POST", "auth/token/revoke-self", token=root)
    bao("GET", "transit/keys/cap-app", token=root, expect=(403,))  # No usable root token remains.

    bindings = []
    for subject, project in (("agent-a", "alpha"), ("agent-b", "beta")):
        private, public = keypair()
        write(f"/vol/client/{subject}.pem", private)
        bindings.append({"issuer": ISSUER, "subject": subject, "project": project,
                         "environment": "lab", "public_key": public, "enabled": True})
    write("/vol/client/rogue.pem", keypair()[0])  # Never enrolled.
    write("/vol/registry/registry.json", json.dumps({"bindings": bindings}))
    now = int(time.time())

    def task(name, operations, expires=3600, budget=1000, principal="agent-a"):
        return {"id": name, "principal": principal, "project": "alpha" if principal == "agent-a" else "beta",
                "environment": "lab", "operations": operations, "repository_ids": [positive],
                "expires_at": now + expires, "max_operations": budget}

    everything = ["repo.read_metadata", "repo.read_content"]
    write("/vol/registry/policy.json", json.dumps({"version": "lab-1", "tasks": [
        task("task-read", everything), task("task-metadata", ["repo.read_metadata"]),
        task("task-expired", everything, expires=-60), task("task-budget", everything, budget=1),
        task("task-beta", everything, principal="agent-b")]}))
    write("/vol/control/containment.json", json.dumps({"disabled_principals": []}))
    write("/vol/control/checkpoint", "0 -")
    write("/vol/audit/audit.jsonl", "")
    State("/vol/state/state.sqlite", AuditLog("/vol/audit/audit.jsonl"), "/vol/control/checkpoint").create()
    print("bootstrap: ok")


if __name__ == "__main__":
    {"enroll": enroll, "unseal": unseal,
     "enroll-import": lambda: enroll(sys.stdin.buffer.read())}[sys.argv[1]]()
