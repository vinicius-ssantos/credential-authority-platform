"""One workspace session: holds the identity and the task so that the code in the workspace holds neither.

The workspace sends a typed request and nothing else. The key, the certificate and the task id are fixed when the
session starts; nothing the caller sends selects any of them.
"""
import hashlib
import json
import os
import secrets
import ssl
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import jwt

from .common import Deny, JsonHandler, request_json, serve_until_stopped
from .identity import AUDIENCE, TOKEN_TYPE, thumbprint

PORT = 8070


def main(admit=None):
    """`admit(headers)` decides who may use the session at all; without it, whoever can reach it."""
    who, task = os.environ["CAP_SUBJECT"], os.environ["CAP_TASK"]
    context = ssl.create_default_context(cafile="/vol/client/ca.crt")
    context.load_cert_chain("/vol/client/session.crt", "/vol/client/session.tls-key")
    key = Path("/vol/client/session.pem").read_bytes()
    bound = thumbprint(ssl.PEM_cert_to_DER_cert(Path("/vol/client/session.crt").read_text()))

    class Handler(JsonHandler):
        def do_POST(self):
            try:
                if self.path != "/v1/operations":
                    raise Deny("not_found", 404)
                body = self.body()
                if admit:
                    admit(self.headers)
                now = int(time.time())
                claims = {"iss": "cap-lab-enrollment", "sub": who, "aud": AUDIENCE, "iat": now, "exp": now + 60,
                          "jti": secrets.token_hex(16), "task": task, "req": hashlib.sha256(body).hexdigest(),
                          "cnf": {"x5t#S256": bound}}
                token = jwt.encode(claims, key, algorithm="EdDSA", headers={"typ": TOKEN_TYPE})
                status, reply = request_json("POST", "https://broker:8080/v1/operations", body,
                                             {"Authorization": "Bearer " + token}, timeout=30, context=context)
                self.reply(status, reply)
            except Deny as denial:
                self.reply(denial.status, {"decision": "deny", "reason": denial.reason})
            except Exception as error:  # Fail closed; exception text could carry payloads.
                print("session_error", type(error).__name__, flush=True)
                self.reply(502, {"decision": "deny", "reason": "broker_unreachable"})

    print("session", json.dumps({"subject": who, "task": task}), flush=True)
    serve_until_stopped(ThreadingHTTPServer(("0.0.0.0", PORT), Handler))


if __name__ == "__main__":
    main()
