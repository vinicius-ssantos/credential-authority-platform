"""Qualify Cloudflare account API token rotation in an empty test account (issue #24).

The owner's test token creates a short-lived child that can only read token metadata, rolls it, and removes it.
No token value, account id or response body is printed: only scenario names, HTTP statuses and error codes.
NOT_TESTED here: a CAP broker path, user tokens, permissions other than the child's, expiry enforcement.
"""
import argparse
import datetime
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.cloudflare.com/client/v4"
PREFIX = "cap-rotation-test-"
CHILD_PERMISSION = "Account API Tokens Read"
REFUSED = {400, 401, 403}


class Stop(Exception):
    pass


def settings(path):
    found = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.partition("=")
        if separator:
            found[name.strip()] = value.strip().strip("\"'")
    account, token = found.get("CF_TEST_ACCOUNT_ID", ""), found.get("CF_TEST_TOKEN", "")
    if not (len(account) == 32 and account.isalnum()):
        raise Stop("CF_TEST_ACCOUNT_ID is missing or is not a 32 character id")
    if len(token) < 20 or not token.isascii() or any(c.isspace() for c in token):
        raise Stop("CF_TEST_TOKEN is missing or malformed")
    return account, token


class Api:
    def __init__(self, base, account):
        self.root = f"{base}/accounts/{account}/tokens"

    def call(self, method, path, token, body=None):
        """(status, result, error codes). The body of a refusal is never kept."""
        request = urllib.request.Request(
            self.root + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, json.load(response).get("result"), []
        except urllib.error.HTTPError as error:
            try:
                codes = [e.get("code") for e in json.load(error).get("errors", [])]
            except (ValueError, AttributeError):
                codes = []
            return error.code, None, codes

    def active(self, token):
        status, result, _ = self.call("GET", "/verify", token)
        return status == 200 and (result or {}).get("status") == "active"

    def refused(self, token):
        return self.call("GET", "/verify", token)[0] in REFUSED

    def leftovers(self, token):
        status, result, _ = self.call("GET", "?per_page=50", token)
        if status != 200:
            raise Stop(f"cannot list tokens http={status}")
        return [t["id"] for t in result if t.get("name", "").startswith(PREFIX)]


def wait(check, seconds):
    """Seconds until check() holds, or None."""
    start = time.monotonic()
    while True:
        if check():
            return round(time.monotonic() - start, 1)
        if time.monotonic() - start >= seconds:
            return None
        time.sleep(1)


def run(base, account, parent, patience=60):
    api, passed, failed, measured = Api(base, account), [], [], {}

    def check(name, ok, detail=""):
        (passed if ok else failed).append(name)
        print(("PASS " if ok else "FAIL ") + name + (f" ({detail})" if detail and not ok else ""), flush=True)
        return ok

    def need(name, ok, detail=""):
        if not check(name, ok, detail):
            raise Stop(name)

    child_id = None
    try:
        need("parent_token_is_active", api.active(parent))
        status, groups, codes = api.call("GET", "/permission_groups", parent)
        group = next((g for g in groups or [] if g.get("name") == CHILD_PERMISSION), None)
        need("child_permission_exists", group is not None, f"http={status} codes={codes}")
        expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
        status, child, codes = api.call("POST", "", parent, {
            "name": PREFIX + secrets.token_hex(4), "expires_on": expires.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "policies": [{"effect": "allow", "resources": {f"com.cloudflare.api.account.{account}": "*"},
                          "permission_groups": [{"id": group["id"]}]}]})
        need("child_created_with_expiry", status == 200 and bool(child), f"http={status} codes={codes}")
        child_id, old = child["id"], child["value"]
        measured["new_token_usable_s"] = wait(lambda: api.active(old), patience)
        need("child_is_active", measured["new_token_usable_s"] is not None)
        status, extra, _ = api.call("POST", "", old, {"name": PREFIX + "denied", "policies": []})
        check("child_cannot_create_tokens", status in (401, 403), f"http={status}")
        status, new, codes = api.call("PUT", f"/{child_id}/value", parent, {})
        need("rotation_returns_a_new_value", status == 200 and isinstance(new, str) and new != old,
             f"http={status} codes={codes}")
        measured["old_value_refused_s"] = wait(lambda: api.refused(old), patience)
        check("old_value_refused_after_rotation", measured["old_value_refused_s"] is not None)
        measured["rotated_value_usable_s"] = wait(lambda: api.active(new), patience)
        check("new_value_active_after_rotation", measured["rotated_value_usable_s"] is not None)
        status, _, codes = api.call("DELETE", f"/{child_id}", parent)
        need("child_deleted", status == 200, f"http={status} codes={codes}")
        measured["deleted_value_refused_s"] = wait(lambda: api.refused(new), patience)
        check("deleted_token_refused", measured["deleted_value_refused_s"] is not None)
    except Stop:
        pass
    except (OSError, ValueError, KeyError, TypeError) as error:
        check("provider_answered_as_expected", False, type(error).__name__)
    finally:
        try:
            for leftover in api.leftovers(parent):
                api.call("DELETE", f"/{leftover}", parent)
            check("cleanup_leaves_nothing", not api.leftovers(parent))
        except (Stop, OSError, ValueError, KeyError, TypeError) as error:
            check("cleanup_leaves_nothing", False, str(error) if isinstance(error, Stop) else type(error).__name__)
    print(json.dumps({"measured": measured, "passed": len(passed), "failed": failed}))
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--token-file", required=True, help="outside the repository: CF_TEST_ACCOUNT_ID, CF_TEST_TOKEN")
    args = parser.parse_args()
    try:
        account, token = settings(args.token_file)
    except (Stop, OSError) as error:
        sys.exit(str(error) if isinstance(error, Stop) else "cannot read the token file")
    sys.exit(run(API, account, token))


if __name__ == "__main__":
    main()
