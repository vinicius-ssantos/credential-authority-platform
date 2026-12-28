#!/usr/bin/env python3
"""CI job identity with real containers: a runner holding only a job token, a gate, the lab broker.

The issuer is synthetic: its tokens have the shape of GitHub Actions OIDC tokens and a key made here.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import Lab, allowed, create_network, denied, docker, revision  # noqa: E402
from workspace import COPY, READ, REACH, search  # noqa: E402

RULE = {"audience": "cap-lab-jobs", "repository_id": "1001", "repository_owner_id": "77",
        "workflow_ref": "acme/app/.github/workflows/release.yml@refs/heads/main",
        "job_workflow_ref": "acme/app/.github/workflows/release.yml@refs/heads/main",
        "ref": "refs/heads/main", "event_name": "push", "runner_environment": "github-hosted"}
# The one wrong value each denied token carries.
OTHER = {"repository_id": "1002", "repository_owner_id": "78", "ref": "refs/pull/7/merge",
         "workflow_ref": "acme/app/.github/workflows/other.yml@refs/heads/main",
         "job_workflow_ref": "evil/shared/.github/workflows/x.yml@refs/heads/main",
         "event_name": "pull_request_target", "runner_environment": "self-hosted"}
# Runs in a throwaway container: the issuer's private key never leaves this process.
MINT = """
import json, sys, time, uuid, jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
rule, other = json.loads(sys.argv[1]), json.loads(sys.argv[2])
key, rogue = rsa.generate_private_key(65537, 2048), rsa.generate_private_key(65537, 2048)
public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
now = int(time.time())
def token(signer=key, algorithm="RS256", drop=None, **changes):
    claims = {k: v for k, v in rule.items() if k != "audience"}
    claims.update(iss="https://token.actions.githubusercontent.com", aud=rule["audience"], iat=now, exp=now + 300,
                  jti=uuid.uuid4().hex, sub="repo:acme/app:ref:refs/heads/main")
    claims.update(changes)
    claims.pop(drop, None)
    return jwt.encode(claims, signer, algorithm=algorithm, headers={"kid": "k1"})
tokens = {"good": token(), "second": token(), "after_revocation": token(),
          "unknown_key": token(signer=rogue), "unsigned": token(signer=None, algorithm="none"),
          "shared_secret": token(signer="x" * 64, algorithm="HS256"),
          "wrong_audience": token(aud="sts.amazonaws.com"), "wrong_issuer": token(iss="https://example.invalid"),
          "expired": token(iat=now - 400, exp=now - 100), "too_old": token(iat=now - 3600, exp=now + 60),
          "missing_claim": token(drop="workflow_ref")}
tokens.update({"other_" + name: token(**{name: value}) for name, value in other.items()})
print(json.dumps({"jwks": {"keys": [dict(public, kid="k1", use="sig")]}, "tokens": tokens}))
"""
CALL = """
import json, sys, urllib.request, urllib.error
token = sys.stdin.read()  # Never an argument: arguments show in process listings and error text.
headers = {"Authorization": "Bearer " + token} if token else {}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    with opener.open(urllib.request.Request("http://gate:8070/v1/operations", data=sys.argv[1].encode(),
                                            method="POST", headers=headers), timeout=40) as reply:
        print(json.dumps({"status": reply.status, "body": json.load(reply)}))
except urllib.error.HTTPError as error:
    print(json.dumps({"status": error.code, "body": json.loads(error.read() or b"{}")}))
"""
WRITE = ("import sys,os\nfor name,text in (('job-rule.json',sys.argv[1]),('job-jwks.json',sys.argv[2])):\n"
         " open('/vol/client/'+name,'w').write(text); os.chmod('/vol/client/'+name,0o600)")


class Jobs:
    def __init__(self, lab):
        self.lab = lab
        self.tokens = {}

    def start(self):
        lab = self.lab
        minted = json.loads(docker("run", "--rm", "--network", "none", lab.image, "python", "-c", MINT,
                                   json.dumps(RULE), json.dumps(OTHER)).stdout)
        self.tokens = minted["tokens"]
        self.open(RULE, minted["jwks"])

    def open(self, rule, jwks):
        """The gate with this rule and these signing keys, and an isolated runner in front of it."""
        lab = self.lab
        create_network(lab.name("runner-net"), internal=True)
        docker("create", "--name", lab.name("runner"), "--network", lab.name("runner-net"), "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--memory", "256m", "--read-only", "--tmpfs", "/tmp",
               lab.image, "python", "-c", "import time; time.sleep(3600)")
        docker("start", lab.name("runner"))
        volume = lab.name("gate")
        docker("volume", "create", volume)
        docker("run", "--rm", "--network", "none", "--volume", f"{lab.name('client')}:/from:ro",
               "--volume", f"{volume}:/vol/client", lab.image, "python", "-c", COPY, "agent-a")
        docker("run", "--rm", "--network", "none", "--volume", f"{volume}:/vol/client", lab.image, "python", "-c",
               WRITE, json.dumps(rule), json.dumps(jwks))
        docker("create", "--name", lab.name("gate"), "--network", lab.name("runner-net"), "--network-alias", "gate",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "256m", "--read-only",
               "--tmpfs", "/tmp", "--volume", f"{volume}:/vol/client:ro", "--env", "CAP_SUBJECT=agent-a",
               "--env", "CAP_TASK=task-read", lab.image, "python", "-m", "cap.jobgate")
        docker("network", "connect", lab.name("ingress"), lab.name("gate"))
        docker("start", lab.name("gate"))
        for _ in range(60):
            if self.reach("gate", 8070) == "open":
                break
            time.sleep(0.5)

    def run(self, code, *arguments, stdin=None):
        return docker("exec", "--interactive", self.lab.name("runner"), "python", "-c", code, *arguments,
                      stdin=stdin).stdout.strip()

    def reach(self, host, port):
        return self.run(REACH, host, str(port))

    def call(self, token):
        return json.loads(self.run(CALL, json.dumps(READ), stdin=self.tokens.get(token, token)))

    def down(self):
        for part in ("gate", "runner"):
            docker("rm", "--force", "--volumes", self.lab.name(part), check=False)
        docker("volume", "rm", "--force", self.lab.name("gate"), check=False)
        docker("network", "rm", self.lab.name("runner-net"), check=False)


def scenarios(lab, jobs):
    reply = jobs.call("good")
    lab.check("admitted_job_reads", allowed(reply), reply)
    before = lab.stats()["issued"]
    lab.check("stolen_token_cannot_be_replayed", denied(jobs.call("good"), "job_token_replayed"))
    lab.check("no_token_no_session", denied(jobs.call(""), "job_token_required"))
    for name, reason in [("unknown_key", "job_token_invalid"), ("unsigned", "job_token_invalid"),
                         ("shared_secret", "job_token_invalid"), ("wrong_audience", "job_token_invalid"),
                         ("wrong_issuer", "job_token_invalid"), ("expired", "job_token_invalid"),
                         ("too_old", "job_token_too_old"),
                         ("missing_claim", "job_not_admitted:workflow_ref"),
                         *(("other_" + claim, "job_not_admitted:" + claim) for claim in OTHER)]:
        reply = jobs.call(name)
        lab.check(name + "_denied", denied(reply, reason), reply)
    lab.check("denials_never_reached_provider", lab.stats()["issued"] == before)
    for label, host, port in (("runner_cannot_reach_broker", "broker", 8080),
                              ("runner_cannot_reach_custody", "bao", 8200),
                              ("runner_cannot_reach_provider", "provider", 8081),
                              ("runner_has_no_internet_egress", "1.1.1.1", 443)):
        observed = jobs.reach(host, port)
        lab.check(label, observed == "closed", observed)
    control = search(lab.name("runner"), ["create_connection"])
    lab.check("key_search_finds_what_is_there", control > 0, control)
    keys = [lab.py("client", f"print(open('/vol/client/agent-a{suffix}').read().splitlines()[1])")
            for suffix in (".pem", ".tls-key")]
    found = search(lab.name("runner"), [*keys, *lab.tokens])
    mounts = docker("inspect", "--format", "{{json .Mounts}}", lab.name("runner")).stdout.strip()
    lab.check("runner_holds_no_key_token_or_volume", found == 0 and mounts == "[]" and len(lab.tokens) > 0,
              (found, mounts))

    # Compromise drill: the pipeline is no longer trusted, so its task goes; a fresh valid token gets nothing.
    version = int(lab.py("broker", "import json;print(json.load(open('/vol/registry/policy.json'))['version'])"))
    changed, _ = lab.administer({"action": "revoke_task", "task_id": "task-read", "expected_version": version})
    reply = jobs.call("after_revocation")
    lab.check("compromise_drill_valid_job_denied_after_revocation",
              "version" in changed and denied(reply, "task_revoked"), (changed, reply))
    docker("stop", "--time", "2", lab.name("gate"))
    lab.check("compromise_drill_stopping_the_gate_ends_access",
              jobs.run("import socket\ntry:\n socket.create_connection(('gate',8070),2);print('open')\n"
                       "except OSError:\n print('closed')") == "closed")


def main():
    lab = Lab()
    jobs = Jobs(lab)
    try:
        lab.up()
        jobs.start()
        scenarios(lab, jobs)
    finally:
        jobs.down()
        lab.down()
    failed = [label for label, result in lab.checks.items() if result != "PASS"]
    print(json.dumps({"revision": revision(), "passed": len(lab.checks) - len(failed), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
