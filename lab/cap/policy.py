"""Deterministic, default-deny authorization over a typed capability catalog."""
import re

from .common import Deny
from .vault import MAX_NAMES, distinct, valid_name, valid_project, valid_reference

# The only operations that exist. Anything else is unknown and denied.
CATALOG = {
    "repo.read_metadata": {"permissions": {"metadata": "read"}, "fields": set()},
    "repo.read_content": {"permissions": {"contents": "read", "metadata": "read"}, "fields": {"path"}},
    "repo.list_issues": {"permissions": {"issues": "read", "metadata": "read"}, "fields": set()},
    "repo.read_issue": {"permissions": {"issues": "read", "metadata": "read"}, "fields": {"number"}},
}
# Database reads are named queries: the caller picks a name, never SQL. The login they use stays in the broker.
DATABASE_CATALOG = {
    "db.list_items": {"role": "reader", "sql": "SELECT id, label FROM items ORDER BY id LIMIT 100"},
}
# Delivery of a project's secrets to a program. Unlike the others, the values leave the broker.
SECRET_OPERATION = "secrets.read"
# Delivery of a short-lived installation token to a program: the one case where a provider token leaves the broker.
TOKEN_OPERATION = "token.issue"
TOKEN_PERMISSIONS = {"contents:read", "issues:read"}  # Read only. A write needs its own rule first.
# Answers who the caller is. It reads nothing, reaches no provider, vault or database, and uses no budget.
VERIFY_OPERATION = "identity.verify"
_SEGMENT = re.compile(r"[A-Za-z0-9_.-]+")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
TASK_FIELDS = {"id", "principal", "project", "environment", "operations", "repository_ids", "expires_at",
               "max_operations", "revoked"}
MAX_GRANT_SECONDS = 24 * 3600
# A standing delegation lasts longer and is bounded per day instead of in total.
MAX_STANDING_SECONDS = 90 * 24 * 3600
DAY = 24 * 3600
MAX_OPERATIONS = 1000


def valid_task(task):
    """Exact shape only: an unknown field or wildcard never widens anything, it invalidates."""
    if not (isinstance(task, dict) and set(task) - {"databases", "secrets", "per_day", "token_permissions"} == TASK_FIELDS
            and isinstance(task["operations"], list) and task["operations"]
            and all(isinstance(o, str) and (o in CATALOG or o in DATABASE_CATALOG
                                          or o in (SECRET_OPERATION, TOKEN_OPERATION, VERIFY_OPERATION)) for o in task["operations"])
            and isinstance(task["repository_ids"], list)):
        return False
    # Each kind of operation names its own targets, and a task without that kind names none.
    repositories = any(o in CATALOG or o == TOKEN_OPERATION for o in task["operations"])
    databases = task.get("databases")
    if any(o in DATABASE_CATALOG for o in task["operations"]):
        if not (isinstance(databases, list) and databases
                and all(isinstance(d, str) and _NAME.fullmatch(d) for d in databases)):
            return False
    elif "databases" in task:
        return False
    if SECRET_OPERATION in task["operations"]:
        secrets = task.get("secrets")
        if not (isinstance(secrets, list) and secrets and all(valid_reference(s) for s in secrets)):
            return False
    elif "secrets" in task:
        return False
    if TOKEN_OPERATION in task["operations"]:
        wanted = task.get("token_permissions")
        if not (isinstance(wanted, list) and wanted and all(isinstance(p, str) for p in wanted)
                and set(wanted) <= TOKEN_PERMISSIONS):
            return False
    elif "token_permissions" in task:
        return False
    if "per_day" in task and not (type(task["per_day"]) is int and 0 < task["per_day"] <= MAX_OPERATIONS
                                  and task["max_operations"] == 0):
        return False
    return (bool(task["repository_ids"]) == repositories
            and all(isinstance(task[k], str) and _NAME.fullmatch(task[k])
                    for k in ("id", "principal", "project", "environment"))
            and all(type(r) is int and r > 0 for r in task["repository_ids"])
            and type(task["expires_at"]) is int and type(task["revoked"]) is bool
            and type(task["max_operations"]) is int and 0 <= task["max_operations"] <= MAX_OPERATIONS)


def validate(document):
    """Return the policy document or deny all use of it."""
    try:
        if (set(document) != {"version", "tasks"} or type(document["version"]) is not int
                or not all(valid_task(t) for t in document["tasks"])
                or len({t["id"] for t in document["tasks"]}) != len(document["tasks"])):
            raise ValueError
    except (TypeError, ValueError, KeyError):
        raise Deny("policy_unavailable", 503) from None
    return document


def apply_change(document, change, bindings, now):
    """Return the next policy. Only tasks can be granted or revoked, only for enrolled identities."""
    if change.get("expected_version") != document["version"]:
        raise Deny("stale_version", 409)
    tasks = [dict(t) for t in document["tasks"]]
    action = change.get("action")
    if action == "grant_task":
        task = change.get("task")
        if not isinstance(task, dict) or "revoked" in task or not valid_task(dict(task, revoked=False)):
            raise Deny("invalid_change", 400)
        if any(t["id"] == task["id"] for t in tasks):
            raise Deny("task_exists", 409)  # An id is never reused: budgets and history stay bound to it.
        if not any(b["enabled"] and (b["subject"], b["project"], b["environment"]) ==
                   (task["principal"], task["project"], task["environment"]) for b in bindings):
            raise Deny("unknown_principal", 403)
        longest = MAX_STANDING_SECONDS if "per_day" in task else MAX_GRANT_SECONDS
        if not now < task["expires_at"] <= now + longest:
            raise Deny("invalid_change", 400)
        tasks.append(dict(task, revoked=False))
    elif action == "revoke_task":
        found = [t for t in tasks if t["id"] == change.get("task_id")]
        if len(found) != 1:
            raise Deny("unknown_task", 404)
        found[0]["revoked"] = True
    else:
        raise Deny("unknown_action", 400)
    return {"version": document["version"] + 1, "tasks": tasks}


def used(document, task_id, entries, now):
    """Requests that count against the task's budget: the last day's for a standing one, otherwise all."""
    standing = any(t["id"] == task_id and "per_day" in t for t in document["tasks"])
    return sum(e.get("event") == "accepted" and e.get("task") == task_id
               and (not standing or e["ts"] > now - DAY) for e in entries)


def unique_object(pairs):
    """Refuse duplicate keys: two readers of one body must not see two requests."""
    names = [name for name, _ in pairs]
    if len(names) != len(set(names)):
        raise ValueError("duplicate key")
    return dict(pairs)


def parse_request(request):
    if not isinstance(request, dict):
        raise Deny("invalid_request", 400)
    operation = request.get("operation")
    if isinstance(operation, str) and operation in DATABASE_CATALOG:
        if set(request) != {"operation", "database"} or not isinstance(request["database"], str) \
                or not _NAME.fullmatch(request["database"]):
            raise Deny("invalid_request", 400)
        return request
    if operation == SECRET_OPERATION:
        names = request.get("names")
        if (set(request) != {"operation", "project", "names"} or not valid_project(request["project"])
                or not isinstance(names, list) or not 0 < len(names) <= MAX_NAMES
                or not all(valid_name(n) for n in names) or not distinct(names)):
            raise Deny("invalid_request", 400)
        return request
    if operation == VERIFY_OPERATION:
        if set(request) != {"operation"}:
            raise Deny("invalid_request", 400)
        return request
    if operation == TOKEN_OPERATION:  # The task fixes the permissions: the request cannot name any.
        if set(request) != {"operation", "repository_id"} or type(request["repository_id"]) is not int:
            raise Deny("invalid_request", 400)
        return request
    if not isinstance(operation, str) or operation not in CATALOG:
        raise Deny("unknown_operation")
    if set(request) != {"operation", "repository_id"} | CATALOG[operation]["fields"]:
        raise Deny("invalid_request", 400)
    if type(request["repository_id"]) is not int:
        raise Deny("invalid_request", 400)
    number = request.get("number")
    if "number" in request and (type(number) is not int or not 0 < number < 2**31):
        raise Deny("invalid_request", 400)
    path = request.get("path")
    if path is not None:
        if not isinstance(path, str) or len(path) > 200 or any(
                part in (".", "..") or not _SEGMENT.fullmatch(part) for part in path.split("/")):
            raise Deny("invalid_path", 400)
    return request


def authorize(policy, binding, task_id, request, used, now):
    """Return the exact provider permissions (or database role) for this request, or raise."""
    tasks = [t for t in policy["tasks"] if t["id"] == task_id]
    if len(tasks) != 1:
        raise Deny("unknown_task")
    task = tasks[0]
    if (task["principal"], task["project"], task["environment"]) != (
            binding["subject"], binding["project"], binding["environment"]):
        raise Deny("task_not_delegated")
    if task.get("revoked"):
        raise Deny("task_revoked")
    if now >= task["expires_at"]:
        raise Deny("task_expired")
    if request["operation"] not in task["operations"]:
        raise Deny("operation_not_granted")
    if request["operation"] == VERIFY_OPERATION:  # No target to check and nothing to count.
        return {}
    database = request["operation"] in DATABASE_CATALOG
    if database and request["database"] not in task["databases"]:
        raise Deny("database_not_granted")
    secrets = request["operation"] == SECRET_OPERATION
    # All or nothing: one name outside the task refuses the whole request.
    if secrets and not all(f"{request['project']}/{n}" in task["secrets"] for n in request["names"]):
        raise Deny("secret_not_granted")
    if not (database or secrets) and request["repository_id"] not in task["repository_ids"]:
        raise Deny("repository_not_granted")
    if used >= task.get("per_day", task["max_operations"]):
        raise Deny("budget_exhausted")
    if database:
        return {"database_role": DATABASE_CATALOG[request["operation"]]["role"]}
    if secrets:
        return {}
    if request["operation"] == TOKEN_OPERATION:
        return dict([p.split(":") for p in task["token_permissions"]], metadata="read")
    return dict(CATALOG[request["operation"]]["permissions"])
