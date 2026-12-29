"""A workload on another machine: its own certificate and signing key, mTLS to the broker, no Docker.

The server is reached by address, but its certificate is checked for the name it was issued to, against the
instance's own authority. Nothing from the bundle is left on disk after the connection is set up.
"""
import hashlib
import http.client
import json
import os
import secrets
import socket
import ssl
import sys
import tempfile
import time
from pathlib import Path

import jwt

from .identity import AUDIENCE, TOKEN_TYPE, thumbprint
from .vault import MAX_DELIVERY

SERVER_NAME = "broker"
ISSUER = "cap-lab-enrollment"
SUBJECT = "remote"
FIELDS = ("ca", "cert", "tls_key", "signing_key")


class Refused(Exception):
    """A stable reason, safe to print."""


def context(bundle):
    result = ssl.create_default_context(cadata=bundle["ca"])
    result.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as directory:  # ssl loads a chain only from files.
        files = []
        for name in ("cert", "tls_key"):
            path = Path(directory) / name
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
                handle.write(bundle[name])
            files.append(path)
        result.load_cert_chain(*files)
    return result


class Connection(http.client.HTTPSConnection):
    """Connect to an address, verify the certificate for the broker's name."""

    def connect(self):
        raw = socket.create_connection((self.host, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=SERVER_NAME)


def assertion(bundle, task, body, now):
    der = ssl.PEM_cert_to_DER_cert(bundle["cert"])
    claims = {"iss": ISSUER, "sub": SUBJECT, "aud": AUDIENCE, "iat": now, "exp": now + 60,
              "jti": secrets.token_hex(16), "task": task, "req": hashlib.sha256(body).hexdigest(),
              "cnf": {"x5t#S256": thumbprint(der)}}
    return jwt.encode(claims, bundle["signing_key"], algorithm="EdDSA", headers={"typ": TOKEN_TYPE})


def fetch(bundle, host, port, task, project, names):
    """The values for one request, or Refused."""
    if not all(isinstance(bundle.get(k), str) for k in FIELDS):
        raise Refused("the identity file is not complete")
    body = json.dumps({"operation": "secrets.read", "project": project, "names": names}).encode()
    try:
        tls = context(bundle)
        assertion_header = "Bearer " + assertion(bundle, task, body, int(time.time()))
    except Exception:  # A damaged certificate or key; library errors may quote what they were given.
        raise Refused("the identity file is not usable") from None
    try:
        connection = Connection(host, port, context=tls, timeout=30)
        try:
            connection.request("POST", "/v1/operations", body, {
                "Authorization": assertion_header,
                "Content-Type": "application/json"})
            response = connection.getresponse()
            reply = json.loads(response.read(MAX_DELIVERY))
            status = response.status
        finally:
            connection.close()
    except ssl.SSLError:
        raise Refused("tls_refused: not this instance, or this identity is not accepted") from None
    except (OSError, http.client.HTTPException, ValueError):
        raise Refused("server_unreachable") from None
    if status != 200:
        raise Refused(str(reply.get("reason")))
    return reply["result"]["values"]


def main():
    """For the self-test: stands for another machine, with the request on standard input."""
    spec = json.load(sys.stdin)
    try:
        values = fetch(spec["bundle"], spec["host"], spec["port"], spec["task"], spec["project"], spec["names"])
    except Refused as refused:
        print(json.dumps({"refused": str(refused)}))
        return
    print(json.dumps({"digests": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in values.items()}}))


if __name__ == "__main__":
    main()
