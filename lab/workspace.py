#!/usr/bin/env python3
"""Workspace sessions with real containers: untrusted code, one session proxy per workspace, the lab broker."""
import io
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import Lab, allowed, create_network, denied, docker, revision  # noqa: E402

# Runs inside the workspace, standing for any code an agent decides to execute there.
CALL = """
import json, sys, urllib.request, urllib.error
url, body = sys.argv[1], sys.argv[2].encode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    with opener.open(urllib.request.Request(url, data=body, method="POST",
                     headers={"Authorization": "Bearer forged", "X-Task": "task-beta"}), timeout=40) as reply:
        print(json.dumps({"status": reply.status, "body": json.load(reply)}))
except urllib.error.HTTPError as error:
    print(json.dumps({"status": error.code, "body": json.loads(error.read() or b"{}")}))
except OSError:
    print(json.dumps({"status": 0, "body": {}}))
"""
REACH = """
import socket, sys
try:
    socket.create_connection((sys.argv[1], int(sys.argv[2])), 2); print("open")
except OSError:
    print("closed")
"""
READ = {"operation": "repo.read_content", "repository_id": 1001, "path": "README.md"}
# session: (lab identity, task it is bound to, workspace it serves)
SESSIONS = {"session-a": ("agent-a", "task-read", "a"), "session-b": ("agent-b", "task-beta", "b"),
            "session-expired": ("agent-a", "task-expired", "a"), "session-foreign": ("agent-b", "task-read", "b")}
COPY = ("import shutil,sys,os\nfor source,target in (('.pem','session.pem'),('.crt','session.crt'),"
        "('.tls-key','session.tls-key')):\n shutil.copy('/from/'+sys.argv[1]+source,'/vol/client/'+target)\n"
        "shutil.copy('/from/ca.crt','/vol/client/ca.crt')\n"
        "for n in os.listdir('/vol/client'): os.chmod('/vol/client/'+n,0o600)")


def search(container, needles):
    """How many places of a container hold one of the needles. Runs outside it: the needles never go in."""
    wanted = [n.encode() for n in needles]
    environment = docker("inspect", "--format", "{{json .Config.Env}}", container).stdout.encode()
    found = int(any(n in environment for n in wanted))
    # The image's files and, separately, the in-memory /tmp that an export does not include.
    for command in (["docker", "export", container], ["docker", "exec", container, "tar", "-C", "/tmp", "-cf", "-", "."]):
        data = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                if member.isfile() and member.size < 2_000_000:
                    content = archive.extractfile(member).read()
                    found += any(n in content for n in wanted)
    return found


class Workspaces:
    def __init__(self, lab):
        self.lab = lab

    def start(self):
        for workspace in ("a", "b"):
            create_network(self.lab.name("ws-" + workspace), internal=True)
            docker("create", "--name", self.lab.name("work-" + workspace), "--network",
                   self.lab.name("ws-" + workspace), "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                   "--memory", "256m", "--read-only", "--tmpfs", "/tmp", self.lab.image, "python", "-c",
                   "import time; time.sleep(3600)")
            docker("start", self.lab.name("work-" + workspace))
        for name, (identity, task, workspace) in SESSIONS.items():
            volume = self.lab.name(name)
            docker("volume", "create", volume)
            docker("run", "--rm", "--network", "none", "--volume", f"{self.lab.name('client')}:/from:ro",
                   "--volume", f"{volume}:/vol/client", self.lab.image, "python", "-c", COPY, identity)
            docker("create", "--name", self.lab.name(name), "--network", self.lab.name("ws-" + workspace),
                   "--network-alias", name, "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                   "--memory", "256m", "--read-only", "--tmpfs", "/tmp", "--volume", f"{volume}:/vol/client:ro",
                   "--env", "CAP_SUBJECT=" + identity, "--env", "CAP_TASK=" + task, self.lab.image,
                   "python", "-m", "cap.session")
            docker("network", "connect", self.lab.name("ingress"), self.lab.name(name))
            docker("start", self.lab.name(name))
        for name, (_, _, workspace) in SESSIONS.items():
            for _ in range(60):
                if self.reach(workspace, name, 8070) == "open":
                    break
                time.sleep(0.5)

    def run(self, workspace, code, *arguments):
        return docker("exec", self.lab.name("work-" + workspace), "python", "-c", code, *arguments).stdout.strip()

    def reach(self, workspace, host, port):
        return self.run(workspace, REACH, host, str(port))

    def call(self, workspace, session, request=READ):
        return json.loads(self.run(workspace, CALL, f"http://{session}:8070/v1/operations", json.dumps(request)))

    def down(self):
        for part in [*SESSIONS, "work-a", "work-b"]:
            docker("rm", "--force", "--volumes", self.lab.name(part), check=False)
        for name in SESSIONS:
            docker("volume", "rm", "--force", self.lab.name(name), check=False)
        for workspace in ("a", "b"):
            docker("network", "rm", self.lab.name("ws-" + workspace), check=False)


def scenarios(lab, spaces):
    reply = spaces.call("a", "session-a")
    lab.check("workspace_reads_through_its_session", allowed(reply), reply)
    reply = spaces.call("b", "session-b")
    lab.check("other_workspace_reads_through_its_own", allowed(reply), reply)

    before = lab.stats()["issued"]
    reply = spaces.call("a", "session-a", dict(READ, task="task-beta"))
    lab.check("workspace_cannot_name_a_task", denied(reply, "invalid_request"), reply)
    reply = spaces.call("a", "session-a", dict(READ, repository_id=1002))
    lab.check("session_cannot_leave_its_grant", denied(reply, "repository_not_granted"), reply)
    reply = spaces.call("a", "session-expired")
    lab.check("expired_task_denied", denied(reply, "task_expired"), reply)
    reply = spaces.call("b", "session-foreign")
    lab.check("identity_of_one_workspace_cannot_use_the_task_of_another", denied(reply, "task_not_delegated"), reply)
    for label, workspace, session in (("workspace_a_cannot_reach_session_b", "a", "session-b"),
                                      ("workspace_b_cannot_reach_session_a", "b", "session-a")):
        lab.check(label, spaces.call(workspace, session)["status"] == 0)
    for label, host, port in (("workspace_cannot_reach_broker", "broker", 8080),
                              ("workspace_cannot_reach_custody", "bao", 8200),
                              ("workspace_cannot_reach_provider", "provider", 8081),
                              ("workspace_has_no_internet_egress", "1.1.1.1", 443)):
        observed = spaces.reach("a", host, port)
        lab.check(label, observed == "closed", observed)
    lab.check("denials_never_reached_provider", lab.stats()["issued"] == before)

    control = search(lab.name("work-a"), ["create_connection"])  # A string the image certainly holds.
    lab.check("secret_search_finds_what_is_there", control > 0, control)
    mounts = docker("inspect", "--format", "{{json .Mounts}}", lab.name("work-a")).stdout.strip()
    lab.check("workspace_mounts_no_volume", mounts == "[]", mounts)
    # The second line of each PEM is the key itself; the header alone appears inside libraries.
    keys = [lab.py("client", f"print(open('/vol/client/agent-a{suffix}').read().splitlines()[1])")
            for suffix in (".pem", ".tls-key")]
    found = search(lab.name("work-a"), [*keys, *lab.tokens])
    lab.check("no_key_or_provider_token_in_the_workspace", found == 0 and len(lab.tokens) > 0, found)

    version = int(lab.py("broker", "import json;print(json.load(open('/vol/registry/policy.json'))['version'])"))
    changed, _ = lab.administer({"action": "revoke_task", "task_id": "task-read", "expected_version": version})
    reply = spaces.call("a", "session-a")
    lab.check("revocation_ends_a_running_session", "version" in changed and denied(reply, "task_revoked"),
              (changed, reply))


def main():
    lab = Lab()
    spaces = Workspaces(lab)
    try:
        lab.up()
        spaces.start()
        scenarios(lab, spaces)
    finally:
        spaces.down()
        lab.down()
    failed = [label for label, result in lab.checks.items() if result != "PASS"]
    print(json.dumps({"revision": revision(), "passed": len(lab.checks) - len(failed), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
