"""Disposable, offline OpenBao capability smoke test; never print raw outputs."""
import argparse
import base64
import json
import re
import secrets
import subprocess
import time
import uuid

def run(*args, stdin=None, timeout=30):
    return subprocess.run(args, input=stdin, text=True, encoding="utf-8",
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"ghcr\.io/openbao/openbao@sha256:[a-f0-9]{64}", args.image):
        parser.error("expected digest-pinned official image")
    name = "cap-m0-02-" + uuid.uuid4().hex[:12]
    root = "cap-synthetic-" + secrets.token_hex(24)
    fixture = secrets.token_hex(16)
    checks = {}
    report = {"schemaVersion": 1, "image": args.image, "mode": "isolated-dev-synthetic", "checks": checks}
    def cli(token, *command, stdin=None):
        return run("docker", "exec", "-i", "-e", "BAO_ADDR=http://127.0.0.1:8200",
                   "-e", "BAO_TOKEN=" + token, name, "bao", *command, stdin=stdin)
    def ok(token, *command, stdin=None):
        result = cli(token, *command, stdin=stdin)
        if result.returncode:
            raise RuntimeError("command failed")
        return result.stdout
    def denied(token, *command):
        result = cli(token, *command)
        return result.returncode != 0 and ("permission denied" in result.stderr.lower() or "403" in result.stderr)
    def record(label, value):
        checks[label] = "PASS" if value else "FAIL"
        if not value:
            raise RuntimeError(label)
    try:
        started = run("docker", "run", "--detach", "--rm", "--name", name,
                      "--network", "none", "--cap-drop", "ALL", "--security-opt",
                      "no-new-privileges", "--memory", "512m", "--cpus", "1",
                      "--log-driver", "none", "--entrypoint", "bao", args.image,
                      "server", "-dev", "-dev-no-store-token", "-dev-listen-address=127.0.0.1:8200",
                      "-dev-root-token-id=" + root)
        record("isolated_start", started.returncode == 0)
        for _ in range(40):
            if cli(root, "status", "-format=json").returncode == 0:
                break
            time.sleep(.5)
        else:
            raise RuntimeError("readiness")
        record("readiness", True)
        ok(root, "kv", "put", "secret/cap-a", "value=" + fixture)
        ok(root, "kv", "put", "secret/cap-b", "value=" + fixture)
        ok(root, "policy", "write", "cap-reader", "-", stdin='path "secret/data/cap-a" { capabilities = ["read"] }\n')
        auth = json.loads(ok(root, "token", "create", "-policy=cap-reader", "-no-default-policy", "-ttl=2m", "-format=json"))["auth"]
        token = auth["client_token"]
        record("bounded_token", 0 < auth["lease_duration"] <= 120)
        record("allowed_read", ok(token, "kv", "get", "-field=value", "secret/cap-a").strip() == fixture)
        record("cross_path_denied", denied(token, "kv", "get", "secret/cap-b"))
        record("write_denied", denied(token, "kv", "put", "secret/cap-a", "value=synthetic"))
        ok(root, "token", "revoke", token)
        record("revoked_token_denied", denied(token, "kv", "get", "secret/cap-a"))
        ok(root, "secrets", "enable", "transit")
        ok(root, "write", "transit/keys/cap-fixture", "type=rsa-2048", "exportable=false")
        key = json.loads(ok(root, "read", "-format=json", "transit/keys/cap-fixture"))["data"]
        record("nonexportable_key", key["exportable"] is False and key["allow_plaintext_backup"] is False)
        ok(root, "policy", "write", "cap-signer", "-", stdin='path "transit/sign/cap-fixture" { capabilities = ["update"] }\n')
        signer = json.loads(ok(root, "token", "create", "-policy=cap-signer", "-no-default-policy", "-ttl=2m", "-format=json"))["auth"]["client_token"]
        message = base64.b64encode(b"CAP synthetic signing fixture").decode()
        signature = json.loads(ok(signer, "write", "-format=json", "transit/sign/cap-fixture", "input=" + message, "signature_algorithm=pkcs1v15"))["data"]["signature"]
        verified = json.loads(ok(root, "write", "-format=json", "transit/verify/cap-fixture", "input=" + message, "signature=" + signature, "signature_algorithm=pkcs1v15"))["data"]["valid"]
        record("sign_and_verify", verified is True)
        record("signer_export_denied", denied(signer, "read", "transit/export/signing-key/cap-fixture"))
        record("signer_secret_read_denied", denied(signer, "kv", "get", "secret/cap-a"))
        ok(root, "token", "revoke", signer)
        record("revoked_signer_denied", denied(signer, "write", "transit/sign/cap-fixture", "input=" + message))
    except Exception as exc:
        report["errorType"] = type(exc).__name__
    finally:
        # Startup may time out after the daemon creates the container.
        # Always attempt cleanup by our unique name, even on startup failure.
        try:
            run("docker", "rm", "-f", name)
        except Exception as exc:
            report["cleanupErrorType"] = type(exc).__name__
        try:
            # A successful listing with no exact match proves observed absence;
            # a daemon/transport error must not be mistaken for absence.
            check = run("docker", "container", "ls", "-a",
                        "--filter", "name=^/" + name + "$",
                        "--format", "{{.Names}}")
            checks["cleanup"] = "PASS" if check.returncode == 0 and not check.stdout.strip() else "FAIL"
        except Exception as exc:
            report["cleanupErrorType"] = type(exc).__name__
            checks["cleanup"] = "FAIL"
    report["status"] = "PASS" if "errorType" not in report and all(v == "PASS" for v in checks.values()) else "FAIL"
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
