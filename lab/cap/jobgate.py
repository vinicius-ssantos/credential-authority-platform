"""A session for one CI job: it opens only to a GitHub Actions OIDC token that matches one exact rule.

The runner holds no CAP key. It presents the short-lived token its platform issued; this process, off the runner,
checks it and uses the workload identity and task fixed at start. Each token opens the session once.
"""
import json
import threading
import time
from pathlib import Path

import jwt

from . import session
from .common import Deny

ISSUER = "https://token.actions.githubusercontent.com"
MAX_AGE = 600
SKEW = 5
# Claims a rule must pin, each to one exact string. Nothing is matched by prefix or pattern.
PINNED = ("repository_id", "repository_owner_id", "workflow_ref", "job_workflow_ref", "ref", "event_name",
          "runner_environment")


class JobGate:
    def __init__(self, rule, keys):
        if sorted(rule) != sorted((*PINNED, "audience")) or not all(isinstance(v, str) and v for v in rule.values()):
            raise ValueError("a rule pins the audience and every claim to one non-empty string")
        self.rule = rule
        self.keys = {k["kid"]: jwt.PyJWK(k, algorithm="RS256").key for k in keys["keys"]}
        self.used = {}
        self.lock = threading.Lock()

    def __call__(self, headers):
        value = headers.get("Authorization") or ""
        if not value.startswith("Bearer "):
            raise Deny("job_token_required", 401)
        self.verify(value[7:])

    def verify(self, token):
        try:
            key = self.keys[jwt.get_unverified_header(token)["kid"]]
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self.rule["audience"], issuer=ISSUER,
                                leeway=SKEW, options={"require": ["iss", "aud", "iat", "exp", "jti"],
                                                      "strict_aud": True})
        except (jwt.PyJWTError, KeyError, TypeError):
            raise Deny("job_token_invalid", 401) from None
        now = time.time()
        if now - claims["iat"] > MAX_AGE + SKEW:
            raise Deny("job_token_too_old", 401)
        for name in PINNED:
            if claims.get(name) != self.rule[name]:
                raise Deny("job_not_admitted:" + name, 403)
        with self.lock:
            self.used = {jti: end for jti, end in self.used.items() if end > now}
            if claims["jti"] in self.used:
                raise Deny("job_token_replayed", 401)
            self.used[claims["jti"]] = claims["iat"] + MAX_AGE + SKEW


def main():
    rule = json.loads(Path("/vol/client/job-rule.json").read_text())
    keys = json.loads(Path("/vol/client/job-jwks.json").read_text())
    session.main(admit=JobGate(rule, keys))


if __name__ == "__main__":
    main()
