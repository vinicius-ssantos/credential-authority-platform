"""Emulator of the GitHub App endpoints the lab uses. NOT GitHub: passing here proves nothing live."""
import json
import secrets
import time
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import jwt

from .common import Deny, JsonHandler
from .issuer import APP_ID, INSTALLATION_ID

REPOSITORIES = {1001: {"name": "cap-sandbox-positive", "installed": True},
                1002: {"name": "cap-sandbox-negative", "installed": False}}
TOKENS = {}
FAULTS = {"issue": "ok", "revoke": "ok"}
STATS = {"issued": 0, "revoked": 0, "tokens": [], "last_scope": None}


class Handler(JsonHandler):
    def bearer(self):
        return (self.headers.get("Authorization") or "").partition(" ")[2]

    def grant(self):
        grant = TOKENS.get(self.bearer())
        if not grant or grant["expires"] <= time.time():
            raise Deny("bad_credentials", 401)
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

    def do_DELETE(self):
        self.dispatch("delete")

    def get(self):
        if self.path == "/_lab/stats":
            return self.reply(200, STATS)
        parts = self.path.strip("/").split("/", 3)
        grant = self.grant()
        if parts[0] != "repositories" or int(parts[1]) not in grant["repositories"]:
            raise Deny("not_found", 404)
        repository = int(parts[1])
        if len(parts) == 2:
            return self.reply(200, {"id": repository, "name": REPOSITORIES[repository]["name"], "private": True})
        if grant["permissions"].get("contents") != "read" or parts[3] != "README.md":
            raise Deny("not_found", 404)
        return self.reply(200, {"path": parts[3], "content": "synthetic fixture marker"})

    def post(self):
        if self.path == "/_lab/faults":
            FAULTS.update(json.loads(self.body()))
            return self.reply(200, FAULTS)
        if self.path != f"/app/installations/{INSTALLATION_ID}/access_tokens":
            raise Deny("not_found", 404)
        try:
            key = Path("/vol/provider/app-public.pem").read_text()
            claims = jwt.decode(self.bearer(), key, algorithms=["RS256"], issuer=str(APP_ID),
                                options={"require": ["iss", "iat", "exp"]})
            if claims["exp"] - claims["iat"] > 600:
                raise Deny("bad_credentials", 401)
        except jwt.PyJWTError:
            raise Deny("bad_credentials", 401) from None
        request = json.loads(self.body())
        installed = [i for i, repo in REPOSITORIES.items() if repo["installed"]]
        # Like GitHub, omitted fields widen to the whole installation.
        repositories = request.get("repository_ids") or installed
        permissions = request.get("permissions") or {"contents": "write", "metadata": "read"}
        if any(i not in installed for i in repositories):
            raise Deny("not_installed", 422)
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
        return self.reply(201, {
            "token": token, "permissions": permissions,
            "repositories": [{"id": i} for i in repositories],
            "expires_at": datetime.fromtimestamp(expires, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})

    def delete(self):
        self.grant()
        if FAULTS["revoke"] == "fail":
            raise Deny("unavailable", 503)
        del TOKENS[self.bearer()]
        STATS["revoked"] += 1
        return self.reply(204)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
