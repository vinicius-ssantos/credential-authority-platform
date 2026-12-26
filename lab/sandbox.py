#!/usr/bin/env python3
"""Stage 2: run the lab against a private sandbox GitHub App, or rehearse it against the emulator.

Live mode reads the App private key from a file on the owner's machine, pipes it into a one-shot
container that imports it into disposable custody, and destroys the lab afterwards. See SANDBOX.md.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from run import LAB, Lab, denied, docker, revision

sys.path.insert(0, str(LAB.parent))
from tools import drift  # noqa: E402

GITHUB_API = "https://api.github.com"
REHEARSAL_KEY = ("from cryptography.hazmat.primitives.asymmetric import rsa;"
                 "from cryptography.hazmat.primitives import serialization as s;"
                 "print(rsa.generate_private_key(65537,2048).private_bytes(s.Encoding.PEM,"
                 "s.PrivateFormat.TraditionalOpenSSL,s.NoEncryption()).decode())")
ALWAYS_NOT_TESTED = ["Provider token expiry by elapsed time (GH-08)", "Revocation timeout against the provider (GH-10)",
                     "Cleanup of the App, key and repositories at GitHub (GH-12, manual)",
                     "TLS inside the lab; egress restriction to the GitHub API only",
                     "Independent human review and production qualification"]


def provider_config(args):
    names = (args.repository, args.negative_repository)
    if not all(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", n or "") for n in names):
        raise SystemExit("repositories must be given as owner/name")
    if args.repository_id == args.negative_repository_id:
        raise SystemExit("positive and negative repositories must differ")
    return {"app_id": args.app_id, "installation_id": args.installation_id,
            "positive_repository_id": args.repository_id,
            "repositories": {str(args.repository_id): args.repository,
                             str(args.negative_repository_id): args.negative_repository}}


def compare_drift(lab):
    """Observed installation grants against the lab's policy and audit. Read only."""
    observed = json.loads(lab.py("broker", "import json,os;from pathlib import Path;from cap import custody;"
                                 "from cap.common import load_json;from cap.issuer import Provider,Signer;"
                                 "c=load_json('/vol/registry/provider.json');"
                                 "t=Path('/vol/broker/bao-token').read_text().strip();"
                                 "j=Signer(os.environ['BAO_URL'],t,c['app_id'],custody.context()).app_jwt();"
                                 "s,b=Provider(os.environ['PROVIDER_URL'],c).installation(j);"
                                 "assert s==200, s;"
                                 "print(json.dumps({k:b.get(k) for k in ('permissions','repository_selection')}))"))
    document = json.loads(lab.py("broker", "print(open('/vol/registry/policy.json').read())"))
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp, "audit.jsonl")
        log.write_text(lab.py("broker", "print(open('/vol/audit/audit.jsonl').read())") + "\n", encoding="utf-8")
        return drift.compare(document, observed, drift.AuditLog(log).entries(), time.time())


def scenarios(lab, config, pem):
    positive = config["positive_repository_id"]
    negative = next(int(k) for k in config["repositories"] if int(k) != positive)

    def short(reply):  # Never echo repository content.
        return {"status": reply["status"], "reason": reply["body"].get("reason"),
                "grant_state": reply["body"].get("grant_state")}

    def confirmed(reply):
        return reply["status"] == 200 and reply["body"].get("grant_state") == "revoked_confirmed"

    reply = lab.call(repository=positive)
    lab.check("GH01_GH02_read_issued_scoped_and_revoked",
              confirmed(reply) and bool(reply["body"]["result"]["content"]), short(reply))
    lab.check("result_has_only_typed_fields",
              set(reply["body"].get("result", {})) == {"path", "sha", "content"}, short(reply))
    reply = lab.call(repository=positive, task="task-metadata", operation="repo.read_metadata")
    lab.check("metadata_read_confirms_private_repository",
              confirmed(reply) and reply["body"]["result"]["private"] is True, short(reply))
    reply = lab.call(repository=negative)
    lab.check("GH04_negative_repository_denied_locally", denied(reply, "repository_not_granted"), short(reply))

    mounts = [("registry", "ro"), ("broker", "ro")]
    networks = ["backend"] + (["egress"] if lab.egress else [])
    result = lab.run("probe", networks, mounts, ["cap.probe"], detach=False, extra=(
        "--env", "BAO_URL=https://bao:8200", "--env", f"PROVIDER_URL={lab.api_url}"))
    lab.outputs.append(result.stdout + result.stderr)
    probes = json.loads(result.stdout or "{}")
    for name in ("issued", "positive_control_read", "negative_repository_denied", "write_refused",
                 "revoke_acknowledged", "read_after_revoke_denied"):
        lab.check("probe_" + name, probes.get(name) is True, probes)
    if "INCIDENT_write_succeeded" in probes:
        lab.check("INCIDENT_write_succeeded_revoke_app_key_now", False, probes)

    # Status codes only: how long the provider took to apply each revocation.
    lab.diagnostics = [line for line in docker("logs", lab.name("broker")).stdout.splitlines()
                       if line.startswith("revocation_")]
    print("\n".join(lab.diagnostics), flush=True)

    result = compare_drift(lab)
    print("drift", json.dumps(result["permissions"]), result["repositories"]["selection"], flush=True)
    lab.check("drift_no_excess_or_missing_permission",
              not result["permissions"]["excess"] and not result["permissions"]["missing"], result["permissions"])
    # The provider does not list selected repositories here, so the run must not claim they match.
    lab.check("drift_repositories_not_claimed_as_matching", result["status"] != "in_sync", result["status"])
    if not lab.egress:  # The fault switch exists only in the emulator.
        lab.fault(installation="excess")
        result = compare_drift(lab)
        lab.fault(installation="ok")
        lab.check("drift_excess_detected", result["status"] == "drift"
                  and result["permissions"]["beyondCatalog"] == ["administration"]
                  and result["repositories"]["excess"] == ["all"], result)

    export = lab.py("broker", "from cap import custody;"
                    "t=open('/vol/broker/bao-token').read();"
                    "print(custody.call('GET','https://bao:8200/v1/transit/export/signing-key/cap-app',token=t)[0])")
    lab.check("GH11_custody_refuses_key_export", export == "403", export)

    corpus = "".join(lab.outputs)
    for part in ("broker", "bao") + (() if lab.egress else ("provider",)):
        logs = docker("logs", lab.name(part))
        corpus += logs.stdout + logs.stderr
    corpus += lab.py("broker", "print(open('/vol/audit/audit.jsonl').read())")
    key_lines = [line for line in pem.splitlines() if line and not line.startswith("-----")]
    lab.check("GH13_no_token_jwt_or_key_in_outputs", "accepted" in corpus and not any(
        marker in corpus for marker in ["ghs_", "eyJ", "PRIVATE KEY", *key_lines]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rehearsal", action="store_true", help="synthetic key and emulator; no GitHub access")
    parser.add_argument("--app-id", type=int)
    parser.add_argument("--installation-id", type=int)
    parser.add_argument("--repository", help="owner/name of the sandbox repository the App is installed on")
    parser.add_argument("--repository-id", type=int)
    parser.add_argument("--negative-repository", help="owner/name of a private repository without the App")
    parser.add_argument("--negative-repository-id", type=int)
    parser.add_argument("--key", type=Path, help="path of the App private key (never copied into the repository)")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.rehearsal:
        args.app_id, args.installation_id = 111, 222
        args.repository, args.repository_id = "rehearsal/positive", 5002
        args.negative_repository, args.negative_repository_id = "rehearsal/negative", 5001
    else:
        required = ("app_id", "installation_id", "repository", "repository_id",
                    "negative_repository", "negative_repository_id", "key")
        missing = [name for name in required if getattr(args, name) is None]
        if missing:
            parser.error("live mode needs: " + ", ".join("--" + n.replace("_", "-") for n in missing))
        if os.environ.get("CI"):
            raise SystemExit("live mode is for the owner's machine, never CI")
        if LAB.parent in args.key.resolve().parents:
            raise SystemExit("keep the private key outside the repository")
    config = provider_config(args)
    lab = Lab(config=config, api_url="http://provider:8081" if args.rehearsal else GITHUB_API,
              egress=not args.rehearsal)
    error = None
    try:
        lab.build()
        lab.pem = (docker("run", "--rm", "--network", "none", lab.image, "python", "-c", REHEARSAL_KEY).stdout
                   if args.rehearsal else args.key.read_text(encoding="ascii"))
        lab.up()
        lab.check("app_key_imported_into_custody", True)
        scenarios(lab, config, lab.pem)
    except Exception as failure:  # Report the type only: messages could echo input.
        # RuntimeError is the driver's own wording; other messages could echo input.
        error = str(failure) if isinstance(failure, RuntimeError) else type(failure).__name__
        print("ERROR", error, flush=True)
    finally:
        lab.down()
    failed = [k for k, v in lab.checks.items() if v != "PASS"]
    not_tested = ALWAYS_NOT_TESTED + (["Everything on real GitHub: this was a rehearsal against the emulator"]
                                      if args.rehearsal else
                                      ["That the negative repository exists (owner attests it)"])
    report = {"mode": "rehearsal" if args.rehearsal else "live-sandbox", "revision": revision(),
              "status": "FAIL" if failed or error else "PASS", "error": error,
              "passed": len(lab.checks) - len(failed), "failed": failed, "checks": lab.checks,
              "not_tested": not_tested, "revocation_diagnostics": getattr(lab, "diagnostics", [])}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("mode", "revision", "status", "passed", "failed", "error")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
