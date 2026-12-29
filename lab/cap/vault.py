"""Project secrets in custody (KV v2). The broker may only read them; the owner's tool may only write them.

A delivered value leaves CAP: the program that receives it can read, copy and keep it. Nothing here revokes it.
"""
import json
import re
import sys
from pathlib import Path

from . import custody
from .audit import AuditLog
from .common import Deny

BAO = "https://bao:8200"
WRITER_TOKEN = "/vol/operator/secret-writer-token"
ADMIN_AUDIT = "/vol/admin/audit.jsonl"
MAX_VALUE = 4096
MAX_NAMES = 32
_PROJECT = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
_NAME = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
# Names that change which code a program runs. Delivering one would be more than handing over a secret.
RESERVED = {"PATH", "PATHEXT", "HOME", "SHELL", "IFS", "ENV", "BASH_ENV", "COMSPEC", "SYSTEMROOT", "NODE_OPTIONS",
            "NODE_PATH", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PERL5OPT", "RUBYOPT", "JAVA_TOOL_OPTIONS"}


def valid_project(project):
    return isinstance(project, str) and bool(_PROJECT.fullmatch(project))


def valid_name(name):
    return (isinstance(name, str) and bool(_NAME.fullmatch(name)) and name not in RESERVED
            and not name.startswith(("LD_", "DYLD_", "GIT_")))


def valid_reference(reference):
    """"project/NAME", as a task lists what it may receive."""
    if not isinstance(reference, str):
        return False
    project, _, name = reference.partition("/")
    return valid_project(project) and valid_name(name)


def valid_value(value):
    return isinstance(value, str) and "\0" not in value and 0 < len(value.encode()) <= MAX_VALUE


class Store:
    """The broker's side: read only."""

    def __init__(self, url, token):
        self.url, self.token = url, token

    def read(self, project, name):
        try:
            status, body = custody.call("GET", f"{self.url}/v1/kv/data/projects/{project}/{name}", token=self.token)
        except OSError:
            raise Deny("custody_unavailable", 503) from None
        if status == 404:
            raise Deny("secret_not_found", 404)
        if status != 200:
            raise Deny("custody_unavailable", 503)
        try:
            value = body["data"]["data"]["value"]
        except (KeyError, TypeError):
            raise Deny("secret_unreadable", 502) from None
        if not valid_value(value):
            raise Deny("secret_unreadable", 502)
        return value


def record(event):
    """One chain with the registry and policy changes, so under the same lock: two writers would break it."""
    import fcntl  # Only here: the owner's tool imports this module on hosts without it.

    with open(ADMIN_AUDIT + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        AuditLog(ADMIN_AUDIT).append(event)


def manage(command, request):
    """The owner's side, in a one-shot container: set, list or delete. It cannot read a value."""
    if not Path(WRITER_TOKEN).exists():
        raise SystemExit("vault: this instance has no secret store; it was created before this feature")
    token = Path(WRITER_TOKEN).read_text(encoding="utf-8").strip()
    project, name = request.get("project"), request.get("name")
    if not valid_project(project) or (command != "list" and not valid_name(name)):
        raise SystemExit("vault: invalid project or variable name")
    if command == "list":
        status, body = custody.call("GET", f"{BAO}/v1/kv/metadata/projects/{project}?list=true", token=token)
        if status not in (200, 404):
            raise SystemExit(f"vault: custody refused ({status}); is it unsealed?")
        return print(json.dumps(sorted(body.get("data", {}).get("keys", [])) if status == 200 else []))
    if command == "set" and not valid_value(request.get("value")):
        raise SystemExit(f"vault: a value has 1 to {MAX_VALUE} bytes and no NUL")
    # Recorded before the change: a change nobody can account for is worse than a record of one that failed.
    record({"event": "secret_change", "admin": "owner", "action": command, "project": project, "name": name})
    if command == "set":
        status, _ = custody.call("POST", f"{BAO}/v1/kv/data/projects/{project}/{name}",
                                 {"data": {"value": request["value"]}}, token)
    else:
        status, _ = custody.call("DELETE", f"{BAO}/v1/kv/metadata/projects/{project}/{name}", token=token)
    if status not in (200, 204):
        raise SystemExit(f"vault: custody refused ({status}); is it unsealed?")
    print("ok")


if __name__ == "__main__":
    try:
        manage(sys.argv[1], json.load(sys.stdin))
    except OSError:  # Stopped or unreachable custody.
        raise SystemExit("vault: custody is not reachable; start the instance") from None
