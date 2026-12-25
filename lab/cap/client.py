"""Synthetic workload. A JSON spec on argv can tamper with the assertion for negative tests."""
import hashlib
import json
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import jwt

from .common import request_json
from .identity import AUDIENCE, TOKEN_TYPE


def main(spec):
    who = spec.get("as", "agent-a")
    body = json.dumps(spec["request"]).encode()
    now = int(time.time())
    claims = {"iss": "cap-lab-enrollment", "sub": who, "aud": AUDIENCE, "iat": now, "exp": now + 60,
              "jti": secrets.token_hex(16), "task": spec.get("task", "task-read"),
              "req": hashlib.sha256(body).hexdigest()}
    claims.update({k: now + v if k in ("iat", "exp") else v for k, v in spec.get("claims", {}).items()})
    key = Path(f"/vol/client/{spec.get('key', who)}.pem").read_bytes()
    token = jwt.encode(claims, key, algorithm="EdDSA", headers={"typ": TOKEN_TYPE})
    if spec.get("unsigned"):
        token = jwt.encode(claims, None, algorithm="none", headers={"typ": TOKEN_TYPE})
    sent = spec.get("send", spec["request"])

    def call(_):
        status, response = request_json("POST", "http://broker:8080/v1/operations", json.dumps(sent).encode(),
                                {"Authorization": "Bearer " + token}, timeout=30)
        return {"status": status, "body": response}

    repeat = spec.get("repeat", 1)
    with ThreadPoolExecutor(max_workers=repeat) as pool:
        print(json.dumps(list(pool.map(call, range(repeat)))))


if __name__ == "__main__":
    main(json.loads(sys.argv[1]))
