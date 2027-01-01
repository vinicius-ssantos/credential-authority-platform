"""One-shot lab enrollment: synthetic identities, custody key and least-privilege signer token."""
import base64
import datetime
import json
import os
import secrets
import sys
import time
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.keywrap import aes_key_wrap_with_padding

from . import custody
from .audit import AuditLog
from .issuer import LAB_CONFIG
from .policy import validate
from .registry import digest, serialize
from .state import State

BAO = "https://bao:8200"
ISSUER = "cap-lab-enrollment"
ADMIN_ISSUER = "cap-lab-administration"
# One key per issuer and environment: this signer reaches the lab key only, with one algorithm.
SIGNER_POLICY = '''path "transit/sign/cap-app/sha2-256" {
  capabilities = ["update"]
  required_parameters = ["input", "signature_algorithm"]
  allowed_parameters = {
    "input" = []
    "signature_algorithm" = ["pkcs1v15"]
  }
}
'''
BACKUP_POLICY = 'path "sys/storage/raft/snapshot" { capabilities = ["read"] }\n'
DATABASE_POLICY = '''path "database/creds/reader" { capabilities = ["read"] }
path "sys/leases/revoke/database/creds/reader/*" { capabilities = ["update"] }
'''
# Recovery authority: rotate and retire this key; it can neither sign nor export.
INCIDENT_POLICY = '''path "transit/keys/cap-app" { capabilities = ["read"] }
path "transit/keys/cap-app/rotate" { capabilities = ["update"] }
path "transit/keys/cap-app/config" { capabilities = ["update"] }
'''


def bao(method, path, body=None, token=None, expect=(200, 204)):
    status, response = custody.call(method, BAO + "/v1/" + path, body, token)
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


def certificate_authority(lifetime=datetime.timedelta(hours=2)):
    """A throwaway lab CA. Its private key exists only inside the enrollment process."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "cap-lab-ca")])
    now = datetime.datetime.now(datetime.timezone.utc)

    def build(subject, public_key, extensions):
        builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(public_key)
                   .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=1))
                   .not_valid_after(now + lifetime)
                   .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), False)
                   .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), False))
        for extension, critical in extensions:
            builder = builder.add_extension(extension, critical)
        return builder.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    def usage(sign_certificates):
        return x509.KeyUsage(True, False, False, False, False, sign_certificates, sign_certificates, False, False)

    authority = build(name, key.public_key(), [(x509.BasicConstraints(ca=True, path_length=0), True),
                                               (usage(True), True)])

    def issue(common_name, alternative, purpose):
        leaf = ec.generate_private_key(ec.SECP256R1())
        certificate = build(x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, common_name)]),
                            leaf.public_key(), [
            (x509.BasicConstraints(ca=False, path_length=None), True), (usage(False), True),
            (x509.ExtendedKeyUsage([purpose]), False), (x509.SubjectAlternativeName([alternative]), False)])
        return certificate, leaf.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption())

    return authority, issue


def enroll_identities():
    authority, issue = certificate_authority()
    write("/vol/registry/ca.crt", authority)
    write("/vol/client/ca.crt", authority)
    certificate, key = issue("broker", x509.DNSName("broker"), x509.ExtendedKeyUsageOID.SERVER_AUTH)
    write("/vol/broker/tls.crt", certificate)
    write("/vol/broker/tls.key", key)

    def client_certificate(file, san, issuer=issue):
        certificate, key = issuer(file, x509.UniformResourceIdentifier(san), x509.ExtendedKeyUsageOID.CLIENT_AUTH)
        write(f"/vol/client/{file}.crt", certificate)
        write(f"/vol/client/{file}.tls-key", key)

    bindings = []
    for subject, project, environment in (("agent-a", "alpha", "lab"), ("agent-b", "beta", "lab"),
                                          ("agent-s", "alpha", "staging")):
        private, public = keypair()
        write(f"/vol/client/{subject}.pem", private)
        san = f"spiffe://cap-lab/{project}/{environment}/{subject}"
        client_certificate(subject, san)
        bindings.append({"issuer": ISSUER, "subject": subject, "project": project, "environment": environment,
                         "san": san, "keys": [{"public_key": public, "not_after": None}], "enabled": True})
    # Never enrolled: a key, a certificate from the trusted CA and one from an untrusted CA.
    write("/vol/client/rogue.pem", keypair()[0])
    client_certificate("rogue", "spiffe://cap-lab/alpha/lab/rogue")
    client_certificate("untrusted", "spiffe://cap-lab/alpha/lab/agent-a", certificate_authority()[1])
    for name in ("agent-a-next", "agent-new"):
        private, public = keypair()
        write(f"/vol/client/{name}.pem", private)
        write(f"/vol/client/{name}.pub", public)
    initial = {"version": 1, "bindings": bindings}
    write("/vol/registry/registry.json", serialize(initial))

    private, public = keypair()
    write("/vol/adminkey/admin.pem", private)
    write("/vol/admin/admins.json", json.dumps({"admins": [
        {"issuer": ADMIN_ISSUER, "subject": "operator", "keys": [{"public_key": public, "not_after": None}]}]}))
    write("/vol/admin/audit.jsonl", "")
    AuditLog("/vol/admin/audit.jsonl").append({"event": "registry_change", "admin": "enrollment", "jti": "-",
                                              "version": 1, "digest": digest(initial), "registry": initial})


def wait_for_bao():
    for _ in range(60):
        try:
            custody.call("GET", BAO + "/v1/sys/seal-status")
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


def enroll_database(root, settings):
    """A database engine whose manager password nobody keeps, and a policy that only issues and revokes reads."""
    bao("POST", "sys/mounts/database", {"type": "database"}, root)
    bao("POST", "database/config/app", {
        "plugin_name": "postgresql-database-plugin", "allowed_roles": "reader",
        "connection_url": "postgresql://{{username}}:{{password}}@postgres:5432/app"
                          "?sslmode=verify-full&sslrootcert=/database-ca.crt",
        "username": "cap_vault", "password": settings["manager_password"]}, root)
    bao("POST", "database/roles/reader", {
        "db_name": "app", "creation_statements": settings["creation"], "revocation_statements": settings["revocation"],
        "default_ttl": "60s", "max_ttl": "60s"}, root)
    bao("POST", "database/rotate-root/app", token=root)
    bao("PUT", "sys/policies/acl/cap-database", {"policy": DATABASE_POLICY}, root)
    write("/vol/registry/database.json", json.dumps(
        {"app": {"host": "postgres", "port": 5432, "name": "app", "ca": settings["ca"]}}))


def enroll(pem=None):
    config = json.loads(os.environ.get("CAP_PROVIDER_CONFIG") or json.dumps(LAB_CONFIG))
    positive = config.setdefault("positive_repository_id", min(int(k) for k in config["repositories"]))
    write(custody.CA, os.environ["CAP_CUSTODY_CA"])
    write("/vol/operator/custody-ca.crt", os.environ["CAP_CUSTODY_CA"])
    wait_for_bao()
    init = bao("PUT", "sys/init", {"secret_shares": 1, "secret_threshold": 1})
    write("/vol/operator/unseal-share", init["keys_base64"][0])
    unseal()
    root = init["root_token"]
    for _ in range(60):  # A fresh raft node needs a moment to become active.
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
        raise SystemExit("bootstrap: imported key does not match the supplied key")
    write("/vol/registry/provider.json", json.dumps(config))
    write("/vol/provider/app-public.pem", key)
    write(custody.LEDGER, "")
    custody.note({"event": "key_baseline", "public_key": key})
    bao("PUT", "sys/policies/acl/cap-signer", {"policy": SIGNER_POLICY}, root)
    database = json.loads(os.environ.get("CAP_DATABASE") or "null")
    if database:
        enroll_database(root, database)
    signer = bao("POST", "auth/token/create-orphan",
                 {"policies": ["cap-signer"] + (["cap-database"] if database else []), "no_default_policy": True, "ttl": "1h", "renewable": False},
                 root)["auth"]["client_token"]
    write("/vol/broker/bao-token", signer)
    # A second environment's key exists, so cross-environment denial is tested against a real key.
    bao("POST", "transit/keys/cap-app-staging", {"type": "rsa-2048", "exportable": False}, root)
    bao("PUT", "sys/policies/acl/cap-backup", {"policy": BACKUP_POLICY}, root)
    write("/vol/operator/backup-token", bao("POST", "auth/token/create-orphan",
          {"policies": ["cap-backup"], "no_default_policy": True, "ttl": "1h", "renewable": False},
          root)["auth"]["client_token"])
    bao("PUT", "sys/policies/acl/cap-incident", {"policy": INCIDENT_POLICY}, root)
    write("/vol/operator/incident-token", bao("POST", "auth/token/create-orphan",
          {"policies": ["cap-incident"], "no_default_policy": True, "ttl": "1h", "renewable": False},
          root)["auth"]["client_token"])
    bao("POST", "auth/token/revoke-self", token=root)
    bao("GET", "transit/keys/cap-app", token=root, expect=(403,))  # No usable root token remains.

    enroll_identities()
    now = int(time.time())

    def task(name, operations, expires=3600, budget=1000, principal="agent-a"):
        return {"id": name, "principal": principal, "project": "beta" if principal == "agent-b" else "alpha",
                "environment": "lab", "operations": operations, "repository_ids": [positive],
                "expires_at": now + expires, "max_operations": budget, "revoked": False}

    everything = ["repo.read_metadata", "repo.read_content"]
    rules = validate({"version": 1, "tasks": [
        task("task-read", everything), task("task-metadata", ["repo.read_metadata"]),
        task("task-expired", everything, expires=-60), task("task-budget", everything, budget=1),
        task("task-beta", everything, principal="agent-b"),
        task("task-new", everything, principal="agent-new")] + [
        dict(task(name, operations, expires=expires, budget=0, principal=principal), repository_ids=[])
        for name, operations, expires, principal in (
            ("task-verify", ["identity.verify"], 3600, "agent-a"),
            ("task-verify-expired", ["identity.verify"], -60, "agent-a"),
            ("task-verify-beta", ["identity.verify"], 3600, "agent-b"))] + ([
        dict(task(name, ["db.list_items"], budget=budget), repository_ids=[], databases=[target])
        for name, target, budget in (("task-db", "app", 1000), ("task-db-other", "other", 1000),
                                     ("task-db-missing", "reports", 1000))] if database else [])})
    write("/vol/registry/policy.json", serialize(rules))
    AuditLog("/vol/admin/audit.jsonl").append({"event": "policy_change", "admin": "enrollment", "jti": "-",
                                              "version": 1, "digest": digest(rules), "policy": rules})
    write("/vol/control/containment.json", json.dumps({"disabled_principals": []}))
    write("/vol/control/checkpoint", "0 -")
    write("/vol/audit/audit.jsonl", "")
    State("/vol/state/state.sqlite", AuditLog("/vol/audit/audit.jsonl"), "/vol/control/checkpoint").create()
    print("bootstrap: ok")


if __name__ == "__main__":
    {"enroll": enroll, "unseal": unseal,
     "enroll-import": lambda: enroll(sys.stdin.buffer.read())}[sys.argv[1]]()
