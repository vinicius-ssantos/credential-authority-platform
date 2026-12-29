"""GitHub App style issuer: custody signs, the provider issues, the broker verifies scope."""
import base64
import json
import re
import time

from .common import Deny, request_json

LAB_CONFIG = {"app_id": 424242, "installation_id": 7777,
              "repositories": {"1001": "cap-lab/cap-sandbox-positive", "1002": "cap-lab/cap-sandbox-negative"}}
GITHUB_HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                  "User-Agent": "cap-lab"}
_FULL_NAME = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


class Signer:
    """Holds a sign-only custody token.

    Custody cannot restrict what is signed with the key: limiting it to App JWTs
    is enforced by this code only.
    """

    def __init__(self, bao_url, token, app_id, context=None):
        self.url, self.token, self.app_id, self.context = bao_url, token, app_id, context

    def app_jwt(self):
        now = int(time.time())
        parts = ({"alg": "RS256", "typ": "JWT"}, {"iss": str(self.app_id), "iat": now - 30, "exp": now + 300})
        signing_input = b".".join(_b64(json.dumps(p).encode()) for p in parts)
        try:
            status, body = request_json("POST", f"{self.url}/v1/transit/sign/cap-app/sha2-256",
                                {"input": base64.b64encode(signing_input).decode(),
                                 "signature_algorithm": "pkcs1v15"},
                                {"X-Vault-Token": self.token}, context=self.context)
        except OSError:
            raise Deny("custody_unavailable", 503) from None
        if status != 200:
            raise Deny("custody_unavailable", 503)
        signature = base64.b64decode(body["data"]["signature"].rsplit(":", 1)[1])
        return (signing_input + b"." + _b64(signature)).decode()


ISSUE_PAGE = 20  # A full page with bodies must stay under the response limit.
ISSUE_BODY = 20000


class Provider:
    """Fixed base URL, fixed paths. Redirects are refused by the HTTP helper."""

    def __init__(self, url, config):
        self.url, self.installation_id = url, int(config["installation_id"])
        self.repositories = {int(k): v for k, v in config["repositories"].items()}
        if not all(_FULL_NAME.fullmatch(name) and ".." not in name for name in self.repositories.values()):
            raise ValueError("invalid repository name in provider configuration")

    def _call(self, method, path, bearer, body=None, limit=None):
        headers = dict(GITHUB_HEADERS, Authorization="Bearer " + bearer)
        timeout = 10 if "https" in self.url else 3
        return request_json(method, self.url + path, body, headers,
                            timeout=timeout if limit is None else min(timeout, limit))

    def issue(self, app_jwt, repository_id, permissions):
        return self._call("POST", f"/app/installations/{self.installation_id}/access_tokens", app_jwt,
                          {"repository_ids": [repository_id], "permissions": permissions})

    def installation(self, app_jwt):
        """Read only: what the App was granted. Used to detect drift."""
        return self._call("GET", f"/app/installations/{self.installation_id}", app_jwt)

    def repository_path(self, repository_id):
        if repository_id not in self.repositories:
            raise Deny("repository_not_configured")
        return "/repos/" + self.repositories[repository_id]

    def read(self, token, request, limit=None):
        suffix = f"/contents/{request['path']}" if "path" in request else ""
        if request.get("operation") == "repo.list_issues":
            suffix = f"/issues?state=open&per_page={ISSUE_PAGE}"
        elif request.get("operation") == "repo.read_issue":
            suffix = f"/issues/{request['number']}"
        return self._call("GET", self.repository_path(request["repository_id"]) + suffix, token, limit=limit)

    def write_probe(self, token, repository_id):
        """Used only by the sandbox probe to prove the provider refuses a write."""
        return self._call("PUT", self.repository_path(repository_id) + "/contents/cap-write-probe.txt", token,
                          {"message": "cap sandbox write probe", "content": "c3ludGhldGlj"})

    def revoke(self, token):
        return self._call("DELETE", "/installation/token", token)


def typed_result(request, body):
    """Return only declared fields. Provider responses can carry credential-bearing URLs."""
    try:
        if request.get("operation") == "repo.list_issues":
            if not isinstance(body, list):
                raise Deny("provider_read_failed", 502)
            # GitHub lists pull requests as issues. `truncated` says another page may exist.
            return {"issues": [{"number": int(i["number"]), "title": str(i["title"])}
                               for i in body if "pull_request" not in i],
                    "truncated": len(body) >= ISSUE_PAGE}
        if request.get("operation") == "repo.read_issue":
            if "pull_request" in body:
                raise Deny("not_an_issue", 404)  # A pull request needs its own grant, which does not exist.
            if body["number"] != request["number"]:
                raise Deny("provider_scope_mismatch", 502)
            text = str(body["body"] or "")
            return {"number": body["number"], "title": str(body["title"]), "state": str(body["state"]),
                    "body": text[:ISSUE_BODY], "truncated": len(text) > ISSUE_BODY}
        if "path" not in request:
            if body["id"] != request["repository_id"]:
                raise Deny("provider_scope_mismatch", 502)
            return {"id": body["id"], "name": str(body["name"]), "private": bool(body["private"])}
        if body["type"] != "file" or body["encoding"] != "base64":
            raise Deny("provider_read_failed", 502)
        return {"path": request["path"], "sha": str(body["sha"]),
                "content": base64.b64decode(body["content"]).decode("utf-8")}
    except (KeyError, TypeError, ValueError):
        raise Deny("provider_read_failed", 502) from None
