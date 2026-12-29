"""Emulator of the GitHub App endpoints the lab uses. NOT GitHub: passing here proves nothing live."""
import base64
import json
import os
import secrets
import time
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import jwt

from .common import Deny, JsonHandler, serve_until_stopped
from .issuer import LAB_CONFIG

CONFIG = json.loads(os.environ.get("CAP_PROVIDER_CONFIG") or json.dumps(LAB_CONFIG))
IDS = sorted(int(k) for k in CONFIG["repositories"])
INSTALLED = CONFIG.get("installed_repository_ids") or [CONFIG.get("positive_repository_id", IDS[0])]
REPOSITORIES = {i: {"name": CONFIG["repositories"][str(i)], "installed": i in INSTALLED} for i in IDS}
TOKENS = {}
FAULTS = {"issue": "ok", "revoke": "ok", "read": "ok", "installation": "ok"}
STATS = {"issued": 0, "revoked": 0, "tokens": [], "last_scope": None, "revoke_attempts": 0, "sink_hits": 0}


class Handler(JsonHandler):
    def bearer(self):
        return (self.headers.get("Authorization") or "").partition(" ")[2]

    def grant(self):
        grant = TOKENS.get(self.bearer())
        if not grant or grant["expires"] <= time.time():
            raise Deny("bad_credentials", 401)
        if grant.get("stall"):
            time.sleep(20)
        if "reads_left" in grant:
            if not grant["reads_left"]:
                raise Deny("bad_credentials", 401)
            grant["reads_left"] -= 1
        return grant

    def dispatch(self, method):
        try:
            getattr(self, method)()
        except Deny as denial:
            self.reply(denial.status, {"message": denial.reason})

    def do_GET(self):
        self.dispatch("get")

    def do_POST(self):
        self.dispatch("post")

    def do_PUT(self):
        self.dispatch("put")

    def do_DELETE(self):
        self.dispatch("delete")

    def get(self):
        if self.path == "/_lab/stats":
            return self.reply(200, STATS)
        if self.path == "/_lab/sink":
            STATS["sink_hits"] += 1
            return self.reply(200, {})
        if self.path == f"/app/installations/{CONFIG['installation_id']}":
            self.app()
            if FAULTS["installation"] == "excess":
                return self.reply(200, {"permissions": {"administration": "read", "contents": "write",
                                                        "metadata": "read"}, "repository_selection": "all"})
            return self.reply(200, {"permissions": {"contents": "read", "metadata": "read"},
                                    "repository_selection": "selected"})
        if self.path.partition("?")[0] == "/installation/repositories":
            listed = [{"id": i, "full_name": REPOSITORIES[i]["name"]} for i in self.grant()["repositories"]]
            return self.reply(200, {"total_count": len(listed), "repositories": listed})
        parts = self.path.strip("/").split("/", 4)
        grant = self.grant()
        repository = self.repository(parts, grant)
        if FAULTS["read"] == "forbidden":
            raise Deny("forbidden", 403)
        if FAULTS["read"] == "redirect":
            self.send_response(302)
            self.send_header("Location", "/_lab/sink")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if FAULTS["read"] == "huge":
            return self.reply(200, {"type": "file", "encoding": "base64", "sha": "0" * 40,
                                    "content": "A" * (2 * 1024 * 1024)})
        if len(parts) == 3:
            return self.reply(200, {"id": repository, "name": parts[2], "private": True})
        if parts[3].partition("?")[0] == "issues":
            return self.issues(grant, parts)
        if grant["permissions"].get("contents") != "read" or parts[3:] != ["contents", "README.md"]:
            raise Deny("not_found", 404)
        return self.reply(200, {
            "type": "file", "encoding": "base64", "sha": "0" * 40,
            "content": base64.b64encode(b"synthetic fixture marker").decode(),
            "download_url": "https://invalid.example/raw?token=" + self.bearer()})

    def issues(self, grant, parts):
        if grant["permissions"].get("issues") != "read":
            raise Deny("forbidden", 403)
        found = [{"number": n, "title": f"synthetic issue {n}", "state": "open", "body": "synthetic body",
                  "comments_url": "https://invalid.example/?token=" + self.bearer()} for n in (1, 2)]
        found[1]["pull_request"] = {"url": "https://invalid.example/pull"}
        if len(parts) == 4:
            return self.reply(200, found)
        for issue in found:
            if parts[4] == str(issue["number"]):
                return self.reply(200, issue)
        raise Deny("not_found", 404)

    def repository(self, parts, grant):
        full_name = "/".join(parts[1:3])
        for repository, known in REPOSITORIES.items():
            if parts[0] == "repos" and known["name"] == full_name and repository in grant["repositories"]:
                return repository
        raise Deny("not_found", 404)

    def put(self):
        grant = self.grant()
        self.repository(self.path.strip("/").split("/", 4), grant)
        if grant["permissions"].get("contents") != "write":
            raise Deny("forbidden", 403)
        return self.reply(201, {})

    def post(self):
        if self.path == "/_lab/faults":
            FAULTS.update(json.loads(self.body()))
            return self.reply(200, FAULTS)
        if self.path != f"/app/installations/{CONFIG['installation_id']}/access_tokens":
            raise Deny("not_found", 404)
        self.app()
        request = json.loads(self.body())
        installed = [i for i, repo in REPOSITORIES.items() if repo["installed"]]
        # Like GitHub, omitted fields widen to the whole installation.
        repositories = request.get("repository_ids") or installed
        permissions = request.get("permissions") or {"contents": "write", "metadata": "read"}
        if any(i not in installed for i in repositories):
            raise Deny("not_installed", 422)
        if FAULTS["issue"] == "refused":
            raise Deny("bad_credentials", 401)
        if FAULTS["issue"] == "excess":
            permissions = dict(permissions, contents="write")
        token = "ghs_synthetic_" + secrets.token_hex(20)
        expires = time.time() + 3600
        TOKENS[token] = {"repositories": repositories, "permissions": permissions, "expires": expires}
        STATS.update(issued=STATS["issued"] + 1, tokens=STATS["tokens"] + [token],
                     last_scope={"repository_ids": repositories, "permissions": permissions})
        if FAULTS["issue"] == "server_error":  # The token exists although the answer says error.
            raise Deny("server_error", 500)
        if FAULTS["issue"] == "hang":
            time.sleep(10)
        answer = {"token": token, "permissions": permissions,
                  "repositories": [{"id": i} for i in repositories],
                  "expires_at": datetime.fromtimestamp(expires, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        if FAULTS["issue"] == "omitted_scope":
            del answer["permissions"], answer["repositories"]
        if FAULTS["issue"] == "extra_repository":
            answer["repositories"] = answer["repositories"] + [{"id": IDS[-1]}]
        if FAULTS["issue"] == "long_lived":
            answer["expires_at"] = "2099-01-01T00:00:00Z"
        if FAULTS["issue"] == "no_expiry":
            del answer["expires_at"]
        if FAULTS["issue"] == "wrong_types":
            answer.update(repositories=7, expires_at=None)
        return self.reply(201, answer)

    def app(self):
        """Require a valid App JWT."""
        try:
            key = Path("/vol/provider/app-public.pem").read_text()
            claims = jwt.decode(self.bearer(), key, algorithms=["RS256"], issuer=str(CONFIG["app_id"]),
                                options={"require": ["iss", "iat", "exp"]})
            if claims["exp"] - claims["iat"] > 600:
                raise Deny("bad_credentials", 401)
        except jwt.PyJWTError:
            raise Deny("bad_credentials", 401) from None

    def delete(self):
        self.grant()
        STATS["revoke_attempts"] += 1
        if FAULTS["revoke"] == "fail":
            raise Deny("unavailable", 503)
        if FAULTS["revoke"] == "flaky":
            FAULTS["revoke"] = "ok"  # Fails once.
            raise Deny("unavailable", 503)
        if FAULTS["revoke"] == "lagging":
            TOKENS[self.bearer()]["reads_left"] = 2  # Accepted a little longer, as a real provider may.
        elif FAULTS["revoke"] == "hanging":
            TOKENS[self.bearer()]["stall"] = True  # Later reads answer too late.
        elif FAULTS["revoke"] != "ineffective":
            del TOKENS[self.bearer()]
        STATS["revoked"] += 1
        return self.reply(204)


if __name__ == "__main__":
    serve_until_stopped(ThreadingHTTPServer(("0.0.0.0", 8081), Handler))
