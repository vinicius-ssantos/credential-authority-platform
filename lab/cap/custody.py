"""Custody transport, throwaway TLS material and the backup/restore drill. Synthetic lab only."""
import base64
import datetime
import json
import os
import ssl
import sys
from pathlib import Path

from .audit import AuditLog
from .common import Deny, request_json

CA = "/vol/registry/custody-ca.crt"
SNAPSHOT = "/vol/operator/custody.snapshot"
# Incident evidence lives outside custody and broker state, so no snapshot can rewind it.
LEDGER = "/vol/ledger/incidents.jsonl"
LEDGER_CHECKPOINT = "/vol/control/incident-checkpoint"
PUBLIC_KEY = "/vol/provider/app-public.pem"


def context():
    return ssl.create_default_context(cafile=CA)


def call(method, url, body=None, token=None, timeout=15):
    headers = {"X-Vault-Token": token} if token else {}
    return request_json(method, url, body, headers, timeout=timeout, context=context())


def pki(names, lifetime=datetime.timedelta(hours=2)):
    """A one-run CA and server certificate. The CA private key is never written anywhere."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    pem = serialization.Encoding.PEM
    now = datetime.datetime.now(datetime.timezone.utc)
    authority_key, server_key = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    authority = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "cap-lab-custody-ca")])

    def build(subject, public_key, extensions):
        builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(authority).public_key(public_key)
                   .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=1))
                   .not_valid_after(now + lifetime)
                   .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(authority_key.public_key()), False)
                   .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), False))
        for extension, critical in extensions:
            builder = builder.add_extension(extension, critical)
        return builder.sign(authority_key, hashes.SHA256()).public_bytes(pem).decode()

    return {
        "ca": build(authority, authority_key.public_key(), [
            (x509.BasicConstraints(ca=True, path_length=0), True),
            (x509.KeyUsage(True, False, False, False, False, True, True, False, False), True)]),
        "cert": build(x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, names[0])]), server_key.public_key(), [
            (x509.BasicConstraints(ca=False, path_length=None), True),
            (x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), False),
            (x509.SubjectAlternativeName([x509.DNSName(n) for n in names]), False)]),
        "key": server_key.private_bytes(pem, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()).decode(),
    }


def raw(method, url, token, data=None):
    """Snapshot bytes are not JSON."""
    import urllib.error
    import urllib.request
    request = urllib.request.Request(url, data=data, method=method, headers={"X-Vault-Token": token})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                         urllib.request.HTTPSHandler(context=context()))
    try:
        with opener.open(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b""


def snapshot(url):
    status, data = raw("GET", url + "/v1/sys/storage/raft/snapshot",
                       Path("/vol/operator/backup-token").read_text())
    if status != 200 or not data:
        raise SystemExit(f"custody: snapshot returned {status}")
    Path(SNAPSHOT).write_bytes(data)
    Path(SNAPSHOT).chmod(0o600)
    return {"bytes": len(data)}


def note(event):
    """Append incident evidence and advance the minimum checkpoint that readers require."""
    entry = AuditLog(LEDGER).append(event)
    Path(LEDGER_CHECKPOINT).write_text(f"{entry['seq']} {entry['hash']}", encoding="utf-8")


def judge(signature, message):
    """Say which key a restored node holds, using only the independent ledger."""
    try:
        entries = AuditLog(LEDGER).entries()
        seq, digest = Path(LEDGER_CHECKPOINT).read_text(encoding="utf-8").split()
        if len(entries) < int(seq) or entries[int(seq) - 1]["hash"] != digest:
            return "evidence_rolled_back"
    except (Deny, OSError, ValueError, IndexError):
        return "evidence_unavailable"
    if any(verifies(signature, message, e["public_key"]) for e in entries if e["event"] == "key_compromised"):
        return "compromised_key_restored"
    current = [e["public_key"] for e in entries if e["event"] in ("key_baseline", "key_replaced")]
    return "key_current" if current and verifies(signature, message, current[-1]) else "unknown_key"


def replace_key(url):
    """Recovery authority path, without CAP: record, rotate, retire the old version, re-enroll."""
    from .issuer import Signer
    config = json.loads(Path("/vol/registry/provider.json").read_text())
    signer = Signer(url, Path("/vol/broker/bao-token").read_text().strip(), config["app_id"], context())
    stale = signer.app_jwt()  # Held only in memory: the negative control for the retired key.
    old = Path(PUBLIC_KEY).read_text()
    note({"event": "key_compromised", "public_key": old})
    incident = Path("/vol/operator/incident-token").read_text()
    for path, body in (("rotate", {}), ("config", {"min_encryption_version": 2, "min_decryption_version": 2})):
        status, _ = call("POST", f"{url}/v1/transit/keys/cap-app/{path}", body, incident)
        if status not in (200, 204):
            raise SystemExit(f"custody: {path} returned {status}")
    status, key = call("GET", url + "/v1/transit/keys/cap-app", token=incident)
    new = key["data"]["keys"]["2"]["public_key"]
    Path(PUBLIC_KEY).write_text(new)  # Stands for replacing the App key in provider settings.
    note({"event": "key_replaced", "public_key": new})
    status, _ = request_json(
        "POST", f"{os.environ['PROVIDER_URL']}/app/installations/{config['installation_id']}/access_tokens",
        {"repository_ids": [config.get("positive_repository_id", 1001)], "permissions": {"metadata": "read"}},
        {"Authorization": "Bearer " + stale})
    return {"old_key_status": status, "replaced": new != old}


def restore(url, corrupt=False):
    """Restore into a fresh node on the quarantine network and prove what came back."""
    import time
    status, init = call("PUT", url + "/v1/sys/init", {"secret_shares": 1, "secret_threshold": 1})
    if status != 200:
        raise SystemExit(f"custody: restore target init returned {status}")
    temporary = init["root_token"]
    call("PUT", url + "/v1/sys/unseal", {"key": init["keys_base64"][0]})

    def active():
        for _ in range(60):
            if call("GET", url + "/v1/sys/health")[0] == 200:
                return
            time.sleep(0.5)
        raise SystemExit("custody: restore target not active")

    active()
    data = Path(SNAPSHOT).read_bytes()
    if corrupt:
        data = data[: len(data) // 2]
    status, _ = raw("POST", url + "/v1/sys/storage/raft/snapshot-force", temporary, data)
    if status not in (200, 204):
        return {"refused": status}
    share = Path("/vol/operator/unseal-share").read_text()
    for _ in range(60):  # The node reloads and needs the ORIGINAL share.
        time.sleep(0.5)
        if call("GET", url + "/v1/sys/seal-status")[1].get("sealed"):
            call("PUT", url + "/v1/sys/unseal", {"key": share})
        if call("GET", url + "/v1/sys/health")[0] == 200:
            break
    active()
    signer = Path("/vol/broker/bao-token").read_text().strip()
    message = base64.b64encode(b"restore-drill").decode()
    status, body = call("POST", url + "/v1/transit/sign/cap-app/sha2-256",
                        {"input": message, "signature_algorithm": "pkcs1v15"}, signer)
    return {
        "temporary_root_valid": call("GET", url + "/v1/transit/keys/cap-app", token=temporary)[0] == 200,
        "snapshot_signer_token_valid": status == 200,
        "key_matches": status == 200 and verifies(body["data"]["signature"], b"restore-drill",
                                                  Path(PUBLIC_KEY).read_text()),
        "verdict": judge(body["data"]["signature"], b"restore-drill") if status == 200 else "unknown_key",
    }


def verifies(signature, message, pem):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    public = serialization.load_pem_public_key(pem.encode())
    try:
        public.verify(base64.b64decode(signature.rsplit(":", 1)[1]), message, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        return False
    return True


def main(argv):
    command = argv[0]
    if command == "pki":
        return print(json.dumps(pki(argv[1:])))
    if command == "pki-persistent":
        return print(json.dumps(pki(argv[1:], datetime.timedelta(days=365))))
    if command == "snapshot":
        return print(json.dumps(snapshot(os.environ["BAO_URL"])))
    if command == "judge-restored":
        url, signer = os.environ["BAO_URL"], Path("/vol/broker/bao-token").read_text().strip()
        status, body = call("POST", url + "/v1/transit/sign/cap-app/sha2-256",
                            {"input": base64.b64encode(b"restore-drill").decode(),
                             "signature_algorithm": "pkcs1v15"}, signer)
        verdict = judge(body["data"]["signature"], b"restore-drill") if status == 200 else "unknown_key"
        return print(json.dumps({"verdict": verdict}))
    if command == "replace-key":
        return print(json.dumps(replace_key(os.environ["BAO_URL"])))
    if command in ("restore", "restore-corrupt"):
        return print(json.dumps(restore(os.environ["BAO_URL"], command.endswith("corrupt"))))
    raise SystemExit("unknown command")


if __name__ == "__main__":
    main(sys.argv[1:])
