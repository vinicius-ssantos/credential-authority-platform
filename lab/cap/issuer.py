"""GitHub App style issuer: custody signs, the provider issues, the broker verifies scope."""
import base64
import json
import time

from .common import Deny, request_json

APP_ID = 424242
INSTALLATION_ID = 7777


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


class Signer:
    """Holds a sign-only custody token.

    Custody cannot restrict what is signed with the key: limiting it to App JWTs
    is enforced by this code only.
    """

    def __init__(self, bao_url, token):
        self.url, self.token = bao_url, token

    def app_jwt(self):
        now = int(time.time())
        parts = ({"alg": "RS256", "typ": "JWT"}, {"iss": str(APP_ID), "iat": now - 30, "exp": now + 300})
        signing_input = b".".join(_b64(json.dumps(p).encode()) for p in parts)
        try:
            status, body = request_json("POST", f"{self.url}/v1/transit/sign/cap-app/sha2-256",
                                {"input": base64.b64encode(signing_input).decode(),
                                 "signature_algorithm": "pkcs1v15"},
                                {"X-Vault-Token": self.token})
        except OSError:
            raise Deny("custody_unavailable", 503) from None
        if status != 200:
            raise Deny("custody_unavailable", 503)
        signature = base64.b64decode(body["data"]["signature"].rsplit(":", 1)[1])
        return (signing_input + b"." + _b64(signature)).decode()


class Provider:
    def __init__(self, url):
        self.url = url

    def _call(self, method, path, bearer, body=None):
        return request_json(method, self.url + path, body, {"Authorization": "Bearer " + bearer}, timeout=3)

    def issue(self, app_jwt, repository_id, permissions):
        return self._call("POST", f"/app/installations/{INSTALLATION_ID}/access_tokens", app_jwt,
                          {"repository_ids": [repository_id], "permissions": permissions})

    def read(self, token, request):
        suffix = f"/contents/{request['path']}" if "path" in request else ""
        return self._call("GET", f"/repositories/{request['repository_id']}{suffix}", token)

    def revoke(self, token):
        return self._call("DELETE", "/installation/token", token)
