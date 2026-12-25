"""Deterministic, default-deny authorization over a typed capability catalog."""
import re

from .common import Deny

# The only operations that exist. Anything else is unknown and denied.
CATALOG = {
    "repo.read_metadata": {"permissions": {"metadata": "read"}, "fields": set()},
    "repo.read_content": {"permissions": {"contents": "read", "metadata": "read"}, "fields": {"path"}},
}
_SEGMENT = re.compile(r"[A-Za-z0-9_.-]+")


def parse_request(request):
    if not isinstance(request, dict):
        raise Deny("invalid_request", 400)
    operation = request.get("operation")
    if not isinstance(operation, str) or operation not in CATALOG:
        raise Deny("unknown_operation")
    if set(request) != {"operation", "repository_id"} | CATALOG[operation]["fields"]:
        raise Deny("invalid_request", 400)
    if type(request["repository_id"]) is not int:
        raise Deny("invalid_request", 400)
    path = request.get("path")
    if path is not None:
        if not isinstance(path, str) or len(path) > 200 or any(
                part in (".", "..") or not _SEGMENT.fullmatch(part) for part in path.split("/")):
            raise Deny("invalid_path", 400)
    return request


def authorize(policy, binding, task_id, request, used, now):
    """Return the exact provider permissions for this request, or raise."""
    tasks = [t for t in policy["tasks"] if t["id"] == task_id]
    if len(tasks) != 1:
        raise Deny("unknown_task")
    task = tasks[0]
    if (task["principal"], task["project"], task["environment"]) != (
            binding["subject"], binding["project"], binding["environment"]):
        raise Deny("task_not_delegated")
    if now >= task["expires_at"]:
        raise Deny("task_expired")
    if request["operation"] not in task["operations"]:
        raise Deny("operation_not_granted")
    if request["repository_id"] not in task["repository_ids"]:
        raise Deny("repository_not_granted")
    if used >= task["max_operations"]:
        raise Deny("budget_exhausted")
    return dict(CATALOG[request["operation"]]["permissions"])
