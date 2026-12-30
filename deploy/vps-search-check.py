"""Owner only: one real repository overview through the sidecar, to check its two values.

Reads the sidecar's API key from stdin and never prints it. Run on the VPS.
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPOSITORY = "vinicius-ssantos/personal-platform-infra"
PORT = 18781


def main():
    key = sys.stdin.read().strip()
    session = None

    def post(method, params=None, number=None):
        nonlocal session
        body = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {}),
                **({"id": number} if number else {})}
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
                   "Authorization": "Bearer " + key, "Host": "repo-research-sidecar.mcp.svc.cluster.local:8081"}
        if session:
            headers["Mcp-Session-Id"] = session
        request = urllib.request.Request(f"http://127.0.0.1:{PORT}/mcp", json.dumps(body).encode(), headers)
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=60) as reply:
            session = reply.headers.get("Mcp-Session-Id") or session
            text = reply.read().decode()
            if reply.headers.get_content_type() == "text/event-stream":
                text = "".join(line[5:] for line in text.splitlines() if line.startswith("data:"))
        return json.loads(text) if text.strip() else {}

    forward = subprocess.Popen(["sudo", "-n", "k3s", "kubectl", "-n", "mcp", "port-forward",
                                "deployment/repo-research-sidecar", f"{PORT}:8081"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        if not forward.stdout.readline():
            return "FAIL: could not reach the sidecar"
        time.sleep(1)
        post("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                            "clientInfo": {"name": "cap-check", "version": "1"}}, 1)
        post("notifications/initialized")
        tools = post("tools/list", {}, 2)["result"]["tools"]
        schema = next(tool["inputSchema"] for tool in tools if tool["name"].endswith("repository_overview"))
        name = next(tool["name"] for tool in tools if tool["name"].endswith("repository_overview"))
        owner, repo = REPOSITORY.split("/")
        known = {"repository": REPOSITORY, "repo": repo, "owner": owner, "full_name": REPOSITORY}
        arguments = {field: known.get(field, REPOSITORY) for field in schema.get("required", [])}
        result = post("tools/call", {"name": name, "arguments": arguments}, 3)
        text = json.dumps(result.get("result", result.get("error")))
        print(text[:800])
        failed = "error" in result or result.get("result", {}).get("isError")
        return "FAIL: the search returned an error" if failed else "PASS: the search worked"
    except urllib.error.HTTPError as error:
        return f"FAIL: the sidecar answered HTTP {error.code}"
    finally:
        forward.terminate()


if __name__ == "__main__":
    outcome = main()
    print(outcome)
    sys.exit(0 if outcome.startswith("PASS") else 1)
