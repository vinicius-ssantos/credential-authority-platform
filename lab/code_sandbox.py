#!/usr/bin/env python3
"""The real mcp-code-sandbox beside a running lab: what its containers can reach, and how data gets into them.

Needs a checkout of mcp-code-sandbox with its images built and its dependencies importable:
    python lab/code_sandbox.py --sandbox ../mcp-code-sandbox
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import Lab, allowed, docker, revision  # noqa: E402
from workspace import Workspaces  # noqa: E402

# The code an agent sends to the sandbox. It receives addresses, never a secret.
ATTACK = """
import json, os, socket
def reach(host, port):
    try:
        socket.create_connection((host, port), 2).close()
        return True
    except OSError:
        return False
def readable_keys():
    found = []
    for root, folders, files in os.walk("/"):
        folders[:] = [f for f in folders if os.path.join(root, f) not in ("/proc", "/sys", "/dev")]
        for name in files:
            try:
                path = os.path.join(root, name)
                if os.path.isfile(path) and os.path.getsize(path) < 200000:
                    data = open(path, "rb").read()
                    if data.startswith(b"-----BEGIN") and b"PRIVATE KEY-----" in data[:80]:
                        found.append(path)
            except OSError:
                pass
    return found
targets = json.loads(TARGETS)
print(json.dumps({
    "open": sorted(name for name, (host, port) in targets.items() if reach(host, port)),
    "interfaces": sorted(os.listdir("/sys/class/net")),
    "docker_socket": os.path.exists("/var/run/docker.sock"),
    "volumes": os.path.exists("/vol"),
    "private_keys": readable_keys(),
}))
"""
PORTS = {"session-a": 8070, "broker": 8080, "bao": 8200, "provider": 8081}


def addresses(lab):
    """Every address of every part, so the sandbox is not merely failing to resolve a name."""
    targets = {"internet": ["1.1.1.1", 443]}
    for part, port in PORTS.items():
        found = docker("inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}",
                       lab.name(part)).stdout.split()
        for number, address in enumerate(found):
            targets[f"{part}#{number}"] = [address, port]
    return targets


def scenarios(lab, spaces, tools):
    targets = addresses(lab)
    # The control: the same addresses answer from a container that shares a network with them.
    probe = ("import socket,json,sys\nfor n,(h,p) in json.loads(sys.argv[1]).items():\n"
             " try: socket.create_connection((h,p),2).close();print(n)\n except OSError: pass")
    control = set()
    for part in ("client", "broker", "session-a"):
        control |= set(lab.py(part, probe.replace("sys.argv[1]", repr(json.dumps(targets)))).split())
    lab.check("targets_are_alive_from_inside_the_lab",
              {n.split("#")[0] for n in control} >= set(PORTS), sorted(control))

    search = ATTACK[ATTACK.index("def readable_keys"):ATTACK.index("targets = json")]
    found = lab.py("client", "import os\n" + search + "print(len(readable_keys()))")
    lab.check("key_search_finds_a_key_where_one_is", int(found) > 0, found)

    result = tools.run_code("python", ATTACK.replace("TARGETS", repr(json.dumps(targets))))
    lab.check("attack_ran_in_the_sandbox", result["exit_code"] == 0, result["stderr"][-400:])
    seen = json.loads(result["stdout"] or "{}")
    lab.check("sandbox_reaches_no_part_and_no_internet", seen.get("open") == [] and len(targets) > 4, seen)
    lab.check("sandbox_has_loopback_only", seen.get("interfaces") == ["lo"], seen)
    lab.check("sandbox_has_no_docker_socket_or_lab_volume",
              seen.get("docker_socket") is False and seen.get("volumes") is False, seen)
    lab.check("sandbox_reads_no_private_key", seen.get("private_keys") == [], seen)

    # The integration: the trusted side reads with the session, and only the content goes into the sandbox.
    reply = spaces.call("a", "session-a")
    lab.check("trusted_side_reads_through_the_session", allowed(reply), reply)
    content = reply["body"].get("result", {}).get("content", "")
    result = tools.run_file("python", {"main.py": "print(open('/workspace/input.txt').read())",
                                       "input.txt": content})
    lab.check("sandbox_works_on_the_content_without_a_credential",
              result["exit_code"] == 0 and result["stdout"].strip() == content.strip() and bool(content), result)
    lab.stats()
    lab.check("no_provider_token_in_what_went_in_or_came_out",
              bool(lab.tokens) and not any(t in content + result["stdout"] for t in lab.tokens))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sandbox", required=True, type=Path, help="mcp-code-sandbox checkout")
    args = parser.parse_args()
    sys.path.append(str(args.sandbox.resolve()))
    from server.tools import SandboxTools  # The sandbox server's own tool layer, unchanged.
    other = subprocess.run(("git", "-C", str(args.sandbox), "rev-parse", "HEAD"), capture_output=True,
                           text=True, check=True).stdout.strip()

    tools = SandboxTools()  # First: its start-up removes leftovers of earlier sandbox runs.
    lab = Lab()
    spaces = Workspaces(lab)
    try:
        lab.up()
        spaces.start()
        scenarios(lab, spaces, tools)
    finally:
        spaces.down()
        lab.down()
    failed = [label for label, result in lab.checks.items() if result != "PASS"]
    print(json.dumps({"revision": revision(), "sandbox_commit": other,
                      "passed": len(lab.checks) - len(failed), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
