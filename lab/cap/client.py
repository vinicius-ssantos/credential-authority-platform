"""Synthetic workload. A JSON spec on argv can tamper with the assertion for negative tests."""
import hashlib
import json
import secrets
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import jwt

from .common import request_json
from .identity import AUDIENCE, TOKEN_TYPE, thumbprint
from .vault import MAX_DELIVERY


def main(spec):
    who = spec.get("as", "agent-a")
    body = spec["raw"].encode() if "raw" in spec else json.dumps(spec["request"]).encode()
    now = int(time.time())
    claims = {"iss": "cap-lab-enrollment", "sub": who, "aud": AUDIENCE, "iat": now, "exp": now + 60,
              "jti": secrets.token_hex(16), "task": spec.get("task", "task-read"),
              "req": hashlib.sha256(body).hexdigest()}
    certificate = spec.get("cert", who)
    context = ssl.create_default_context(cafile="/vol/client/ca.crt")
    if certificate:
        context.load_cert_chain(f"/vol/client/{certificate}.crt", f"/vol/client/{certificate}.tls-key")
    bound = spec.get("bound_to", certificate or who)
    der = ssl.PEM_cert_to_DER_cert(Path(f"/vol/client/{bound}.crt").read_text())
    claims["cnf"] = {"x5t#S256": thumbprint(der)}
    claims.update({k: now + v if k in ("iat", "exp") else v for k, v in spec.get("claims", {}).items()})
    key = Path(f"/vol/client/{spec.get('key', who)}.pem").read_bytes()
    token = jwt.encode(claims, key, algorithm="EdDSA", headers={"typ": TOKEN_TYPE})
    if spec.get("unsigned"):
        token = jwt.encode(claims, None, algorithm="none", headers={"typ": TOKEN_TYPE})
    sent = spec.get("send", spec["request"])

    def call(_):
        headers = dict(spec.get("headers", {}), Authorization="Bearer " + token)
        try:
            payload = body if "raw" in spec else json.dumps(sent).encode()
            status, response = request_json("POST", "https://broker:8080/v1/operations", payload,
                                            headers, timeout=30, context=context, limit=MAX_DELIVERY)
        except OSError:
            status, response = 0, {"reason": "tls_refused"}
        return {"status": status, "body": response}

    repeat = spec.get("repeat", 1)
    with ThreadPoolExecutor(max_workers=repeat) as pool:
        print(json.dumps(list(pool.map(call, range(repeat)))))


if __name__ == "__main__":
    main(json.loads(sys.argv[1]))
