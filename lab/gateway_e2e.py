#!/usr/bin/env python3
"""Run a real central-mcp-gateway container against the real lab broker (#18). Synthetic only.

The gateway lives in another repository, so this is not part of CI here:
    docker build -t cap-gateway-e2e:local <gateway checkout>
    python3 -B lab/gateway_e2e.py --image cap-gateway-e2e:local --gateway <the same checkout>

The reported revision is that checkout's clean HEAD, and only after the package inside the image
is compared file by file with it.
"""
import argparse
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time

from cap.issuer import LAB_CONFIG
from run import Lab, docker, revision

TOOL = "github.read_file_brokered"
NOT_TESTED = [
    "Real GitHub (the provider is an emulator)", "An OAuth caller end to end",
    "Any deployed gateway or host", "Issue and rotation of the gateway's workload key",
    "A compromised gateway: it can use any task mapped to it", "Independent human review",
]
REQUEST = """
import json, sys, urllib.request, urllib.error
spec = json.load(sys.stdin)
headers = {"Content-Type": "application/json", "Accept": "application/json"}
if spec["token"]:
    headers["Authorization"] = "Bearer " + spec["token"]
body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": spec["method"], "params": spec["params"]}).encode()
try:
    with urllib.request.urlopen(urllib.request.Request("http://gateway:8080/mcp", body, headers), timeout=60) as r:
        print(json.dumps([r.status, r.read().decode()]))
except urllib.error.HTTPError as e:
    print(json.dumps([e.code, e.read().decode()]))
"""
PACKAGE = "src/central_mcp_gateway/"
HASH_IMAGE = """
import hashlib, json, pathlib, central_mcp_gateway as package
root = pathlib.Path(package.__file__).parent
print(json.dumps({p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}))
"""


def verified_revision(image, checkout):
    """Return (commit, image id), or stop: a report must not name code that was not run."""
    def git(*args):
        return subprocess.run(("git", "-C", checkout) + args, capture_output=True, check=True).stdout

    if git("status", "--porcelain").strip():
        sys.exit("gateway checkout is not clean")
    commit = git("rev-parse", "HEAD").decode().strip()
    expected = {name[len(PACKAGE):]: hashlib.sha256(git("show", f"{commit}:{name}")).hexdigest()
                for name in git("ls-tree", "-r", "--name-only", commit, PACKAGE).decode().split("\n") if name}
    identity = docker("image", "inspect", image, "--format", "{{.Id}}").stdout.strip()
    built = json.loads(docker("run", "--rm", "--network", "none", "--entrypoint", "python", identity,
                              "-c", HASH_IMAGE).stdout)
    if not expected or built != expected:
        differing = sorted(k for k in set(built) | set(expected) if built.get(k) != expected.get(k))
        sys.exit(f"image does not match {commit}: {differing[:5]}")
    return commit, identity


def main(image, checkout):
    gateway_revision, image = verified_revision(image, checkout)
    config = dict(LAB_CONFIG, installed_repository_ids=[1001, 1002])
    lab = Lab(config=config)
    tokens = {"a": secrets.token_hex(24), "b": secrets.token_hex(24)}
    bodies, confirmations = [], []

    def mcp(caller, method, params):
        done = docker("exec", "--interactive", lab.name("client"), "python", "-c", REQUEST,
                      stdin=json.dumps({"token": tokens.get(caller), "method": method, "params": params}))
        status, body = json.loads(done.stdout)
        bodies.append(body)
        return status, json.loads(body or "{}")

    def content(reply):
        return json.loads(reply["result"]["content"][0]["text"])

    def read(caller, repository, path="README.md", **extra):
        """Repository content needs the gateway's confirmation round trip first."""
        params = {"name": TOOL, "arguments": dict({"repository_id": repository, "path": path}, **extra)}
        status, reply = mcp(caller, "tools/call", params)
        if "result" in reply and content(reply).get("code") == "CONFIRMATION_REQUIRED":
            confirmations.append((caller, lab.stats()["issued"]))  # Counted before confirming.
            params["confirmation_token"] = content(reply)["confirmation_token"]
            status, reply = mcp(caller, "tools/call", params)
        if "result" in reply:
            return status, content(reply)
        return status, reply.get("error", reply)

    def refused(answer, reason):
        return answer[1].get("message") == f"Credential broker refused: {reason}"

    def served(answer):
        return answer[0] == 200 and answer[1].get("content") == "synthetic fixture marker" \
            and answer[1].get("grant_state") == "revoked_confirmed"

    try:
        lab.up()
        granted, _ = lab.administer({"action": "grant_task", "expected_version": 1, "task": {
            "id": "task-gateway-b", "principal": "agent-a", "project": "alpha", "environment": "lab",
            "operations": ["repo.read_content"], "repository_ids": [1002],
            "expires_at": int(time.time()) + 3600, "max_operations": 100}})
        os.environ.update(GATEWAY_PUBLIC_BEARER_TOKEN=tokens["a"], GATEWAY_OWNER_BEARER_TOKEN=tokens["b"])
        settings = {
            "GATEWAY_TOOL_ALLOWLIST": TOOL, "GATEWAY_CACHE_ENABLED": "true",
            "GATEWAY_CAP_BROKER_URL": "https://broker:8080", "GATEWAY_CAP_CA_FILE": "/vol/client/ca.crt",
            "GATEWAY_CAP_CLIENT_CERT_FILE": "/vol/client/agent-a.crt",
            "GATEWAY_CAP_CLIENT_KEY_FILE": "/vol/client/agent-a.tls-key",
            "GATEWAY_CAP_SIGNING_KEY_FILE": "/vol/client/agent-a.pem",
            "GATEWAY_CAP_ISSUER": "cap-lab-enrollment", "GATEWAY_CAP_SUBJECT": "agent-a",
            "GATEWAY_CAP_TASKS": json.dumps({"public-client": "task-read", "owner-token": "task-gateway-b"})}
        docker("run", "--detach", "--name", lab.name("gateway"), "--network", lab.name("ingress"),
               "--network-alias", "gateway", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "--read-only", "--tmpfs", "/tmp", "--volume", f"{lab.name('client')}:/vol/client:ro",
               *[a for name, value in settings.items() for a in ("--env", f"{name}={value}")],
               "--env", "GATEWAY_PUBLIC_BEARER_TOKEN", "--env", "GATEWAY_OWNER_BEARER_TOKEN", image)
        lab.wait_port("client", "gateway", 8080)
        lab.check("second_task_granted", granted.get("version") == 2, granted)

        listed = mcp("a", "tools/list", {})[1].get("result", {}).get("tools", [])
        lab.check("only_the_brokered_tool_is_listed", [t["name"] for t in listed] == [TOOL], listed)
        first = read("a", 1001)
        lab.check("caller_a_reads_its_repository", served(first), first)
        lab.check("nothing_issued_until_confirmed", confirmations == [("a", 0)] and lab.stats()["issued"] == 1,
                  confirmations)
        lab.check("broker_scoped_the_token_to_it", lab.stats()["last_scope"] == {
            "repository_ids": [1001], "permissions": {"contents": "read", "metadata": "read"}})
        other = read("b", 1002)
        lab.check("caller_b_reads_its_repository", served(other), other)

        issued = lab.stats()["issued"]
        for label, answer, reason in (
                ("caller_a_cannot_read_b", read("a", 1002), "repository_not_granted"),
                ("caller_b_cannot_read_a", read("b", 1001), "repository_not_granted"),
                ("path_traversal_refused", read("a", 1001, "../secrets"), "invalid_path")):
            lab.check(label, refused(answer, reason), answer)
        smuggled = read("a", 1001, task="task-gateway-b")
        lab.check("caller_cannot_name_a_task", smuggled[1].get("code") == -32602, smuggled)
        anonymous = read("nobody", 1001)
        lab.check("unauthenticated_refused", anonymous[0] == 401, anonymous)
        lab.check("refusals_issued_no_credential", lab.stats()["issued"] == issued)

        again = read("a", 1001)
        lab.check("answers_are_not_cached", served(again) and lab.stats()["issued"] == issued + 1, again)
        lab.administer({"action": "revoke_task", "expected_version": 2, "task_id": "task-gateway-b"})
        revoked = read("b", 1002)
        lab.check("revoked_task_refused_on_the_next_call", refused(revoked, "task_revoked"), revoked)

        docker("stop", "--time", "1", lab.name("broker"))
        down = read("a", 1001)
        lab.check("broker_down_fails_closed", down[1].get("data", {}).get("code") == "CAP_UNAVAILABLE", down)
        lab.restart_broker()
        back = read("a", 1001)
        lab.check("broker_back_serves_again", served(back), back)

        probe = ("import socket\ntry:\n socket.create_connection(('{}',{}),2);print('open')\n"
                 "except OSError:\n print('closed')")
        for host, port in (("bao", 8200), ("provider", 8081)):
            observed = docker("exec", lab.name("gateway"), "python", "-c", probe.format(host, port)).stdout.strip()
            lab.check(f"gateway_cannot_reach_{host}", observed == "closed", observed)

        lab.stats()  # Collect every token the provider issued.
        logs = docker("logs", lab.name("gateway"))
        logged = logs.stdout + logs.stderr
        lab.check("audit_of_the_gateway_names_the_tool", TOOL in logged)
        lab.check("no_provider_token_reaches_gateway_or_caller",
                  lab.tokens and not any(t in logged or any(t in b for b in bodies) for t in lab.tokens))
        lab.check("no_caller_token_in_gateway_logs", not any(t in logged for t in tokens.values()))
        audit = lab.py("broker", "print(open('/vol/audit/audit.jsonl').read())")
        lab.check("broker_audit_separates_the_tasks", "task-read" in audit and "task-gateway-b" in audit)
    finally:
        docker("rm", "--force", lab.name("gateway"), check=False)
        lab.down()
    failed = [k for k, v in lab.checks.items() if v != "PASS"]
    print(json.dumps({"cap": revision(), "gateway": gateway_revision, "gateway_image": image,
                      "status": "FAIL" if failed else "PASS",
                      "passed": len(lab.checks) - len(failed), "failed": failed, "not_tested": NOT_TESTED}))
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--gateway", required=True, help="clean checkout the image was built from")
    arguments = parser.parse_args()
    sys.exit(main(arguments.image, arguments.gateway))
