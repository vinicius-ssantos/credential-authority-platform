"""Shared helpers for the synthetic lab."""
import http.client
import ipaddress
import json
import threading
import signal
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path

MAX_BODY = 16 * 1024
MAX_RESPONSE = 1024 * 1024
# 100.64.0.0/10 is what mesh VPNs such as Tailscale hand out; it is not routed on the public internet.
PRIVATE = tuple(ipaddress.IPv4Network(n) for n in
                ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10"))


class Deny(Exception):
    """A refusal with a stable reason code. Never carries secret material."""

    def __init__(self, reason, status=403):
        super().__init__(reason)
        self.reason = reason
        self.status = status


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def request_json(method, url, body=None, headers=None, timeout=5, context=None, limit=MAX_RESPONSE):
    """Return (status, parsed JSON). Transport failures raise OSError."""
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    opener = _OPENER if context is None else urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect, urllib.request.HTTPSHandler(context=context))
    try:
        with opener.open(request, timeout=timeout) as response:
            status, raw = response.status, response.read(limit + 1)
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read(limit + 1)
    except http.client.HTTPException as error:
        raise OSError("malformed response") from error
    if len(raw) > limit:
        raise OSError("response too large")
    try:
        return status, json.loads(raw) if raw else {}
    except ValueError:
        return status, {}


class JsonHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Default access logs could echo request lines; the audit log is the record.

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 <= length <= MAX_BODY:
            # Drain a moderate excess so the caller reads the reason instead of a connection reset.
            if 0 < length <= 4 * MAX_BODY:
                self.rfile.read(length)
            raise Deny("payload_too_large", 413)
        return self.rfile.read(length)

    def reply(self, status, payload=None):
        raw = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def serve_until_stopped(server):
    """PID 1 ignores SIGTERM unless it handles it. Stop accepting, let requests in flight finish, then leave."""
    server.daemon_threads = False  # server_close() then waits for them.
    # shutdown() blocks until serve_forever() returns, so it cannot run in the handler itself.
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    server.serve_forever()
    server.server_close()


def listen_address(value):
    """ADDRESS:PORT on a private or loopback IPv4 address. A public or wildcard address is refused."""
    host, _, port = value.rpartition(":")
    try:
        address = ipaddress.IPv4Address(host)
        number = int(port)
    except ValueError:
        raise SystemExit("cap: --address takes IPv4:PORT") from None
    if not (0 < number < 65536 and any(address in network for network in PRIVATE)):
        raise SystemExit("cap: listen only on a private or loopback address, such as a VPN's 100.x address")
    return f"{address}:{number}"
