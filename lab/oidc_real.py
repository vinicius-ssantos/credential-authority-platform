#!/usr/bin/env python3
"""The job gate against real GitHub Actions OIDC tokens. Runs only in a job with `id-token: write`.

The rule admits this workflow on a push to main and nothing else, so a pull request run proves that a genuine
token from an untrusted ref is refused. The provider behind the gate is the synthetic emulator: the tokens are the
only real thing here, they live a few minutes, and they never reach an argument, a file or a log.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobs import Jobs  # noqa: E402
from run import Lab, allowed, denied, docker, revision  # noqa: E402

KEYS = "https://token.actions.githubusercontent.com/.well-known/jwks"
AUDIENCE = "cap-lab-jobs-real"
WORKFLOW = "vinicius-ssantos/credential-authority-platform/.github/workflows/validation.yml@refs/heads/main"
# One container without network holds the tokens; only reason codes come back.
VERIFY = """
import json, sys, jwt
from cap.common import Deny
from cap.jobgate import PINNED, JobGate
data = json.load(sys.stdin)
token, keys = data["token"], data["jwks"]
claims = jwt.decode(token, options={"verify_signature": False})
own = dict({name: claims.get(name) for name in PINNED}, audience=data["audience"])
def reason(rule, value, gate=None):
    try:
        (gate or JobGate(rule, keys)).verify(value)
    except Deny as denial:
        return denial.reason
    return "admitted"
head, body, signature = token.split(".")
middle = len(signature) // 2
tampered = ".".join((head, body, signature[:middle] + ("A" if signature[middle] != "A" else "B")
                     + signature[middle + 1:]))
gate = JobGate(own, keys)
result = {"own_claims": reason(own, token, gate), "again": reason(own, token, gate),
          "tampered": reason(own, tampered), "audience": reason(dict(own, audience="someone-else"), token)}
result.update({name: reason(dict(own, **{name: own[name] + "-other"}), token) for name in PINNED})
print(json.dumps(result))
"""


def request_token():
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=" + urllib.parse.quote(AUDIENCE)
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)["value"]


def github_keys():
    with urllib.request.urlopen(KEYS, timeout=30) as reply:
        keys = json.load(reply)["keys"]
    return {"keys": [k for k in keys if k.get("kty") == "RSA"]}


def rule():
    """Fixed here, not read from the token. Only the runner kind follows where the platform put the job."""
    return {"audience": AUDIENCE, "repository_id": "1474922139", "repository_owner_id": "56230387",
            "workflow_ref": WORKFLOW, "job_workflow_ref": WORKFLOW, "ref": "refs/heads/main", "event_name": "push",
            "runner_environment": os.environ["RUNNER_ENVIRONMENT"]}


def scenarios(lab, jobs, trusted, jwks):
    token = request_token()
    verified = json.loads(docker("run", "--rm", "--interactive", "--network", "none", lab.image, "python", "-c",
                                 VERIFY, stdin=json.dumps({"token": token, "jwks": jwks,
                                                           "audience": AUDIENCE})).stdout)
    lab.check("real_signature_verifies_with_githubs_published_keys", verified.pop("own_claims") == "admitted",
              verified)
    lab.check("real_token_replay_refused", verified.pop("again") == "job_token_replayed", verified)
    for name in ("tampered", "audience"):
        lab.check(f"real_token_{name}_refused", verified[name] == "job_token_invalid", verified[name])
        del verified[name]
    for claim, reason in verified.items():
        lab.check(f"real_token_other_{claim}_refused", reason == "job_not_admitted:" + claim, reason)

    before = lab.stats()["issued"]
    seen = [token := request_token()]
    reply = jobs.call(token)
    if trusted:
        lab.check("trusted_main_push_reads", allowed(reply), reply)
        lab.check("real_token_cannot_be_replayed", denied(jobs.call(token), "job_token_replayed"))
        version = int(lab.py("broker", "import json;print(json.load(open('/vol/registry/policy.json'))['version'])"))
        changed, _ = lab.administer({"action": "revoke_task", "task_id": "task-read", "expected_version": version})
        seen.append(token := request_token())
        reply = jobs.call(token)
        lab.check("compromise_drill_new_real_token_denied_after_revocation",
                  "version" in changed and denied(reply, "task_revoked"), (changed, reply))
    else:
        reason = reply["body"].get("reason", "")
        lab.check("untrusted_ref_with_a_genuine_token_refused",
                  reply["status"] == 403 and reason.startswith("job_not_admitted:"), reply)
        lab.check("refusal_never_reached_provider", lab.stats()["issued"] == before)
    logs = "".join(sum(([r.stdout, r.stderr] for r in (docker("logs", lab.name(p)) for p in ("broker", "gate"))), []))
    lab.check("tokens_are_not_logged", not any(value.split(".")[2] in logs for value in seen))


def main():
    if "ACTIONS_ID_TOKEN_REQUEST_URL" not in os.environ:
        print("NOT_TESTED: this needs a GitHub Actions job with id-token: write", file=sys.stderr)
        return 2
    trusted = (os.environ["GITHUB_EVENT_NAME"], os.environ["GITHUB_REF"]) == ("push", "refs/heads/main")
    lab = Lab()
    jobs = Jobs(lab)
    try:
        lab.up()
        jwks = github_keys()
        jobs.open(rule(), jwks)
        scenarios(lab, jobs, trusted, jwks)
    finally:
        jobs.down()
        lab.down()
    failed = [label for label, result in lab.checks.items() if result != "PASS"]
    print(json.dumps({"revision": revision(), "trusted_run": trusted, "passed": len(lab.checks) - len(failed),
                      "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
