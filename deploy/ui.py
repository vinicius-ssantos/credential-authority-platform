#!/usr/bin/env python3
"""Local operator page for a running instance: `python deploy/ui.py [--name NAME]`.

Listens on 127.0.0.1 only. Two tokens are printed at start: the operator one may create and revoke tasks and stop
the instance, the viewer one may only look and simulate. It never takes or shows a key, share or file content.
"""
import argparse
import hmac
import importlib.util
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC = Path(__file__).resolve().parent / "ui"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; " \
      "frame-ancestors 'none'; base-uri 'none'"
MAX_BODY = 4096


class Refused(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def number(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, "a number is missing or out of range")
    return value


def text(value):
    if not isinstance(value, str) or not 0 < len(value) <= 100:
        raise Refused(400, "a field is missing or too long")
    return value


def operations(metadata_only):
    if type(metadata_only) is not bool:
        raise Refused(400, "metadata_only must be true or false")
    return ["repo.read_metadata"] + ([] if metadata_only else ["repo.read_content"])


def overview(instance, body):
    return json.loads(instance.one_shot("overview", mounts=[(v, "ro") for v in ("registry", "audit")]))


def simulate(instance, body):
    request = {"operation": text(body.get("operation")),
               "repository_id": number(body.get("repository_id"), 1, 2**53)}
    if request["operation"] == "repo.read_content":
        request["path"] = "README.md"  # The policy does not decide by path.
    question = {"task": text(body.get("task")), "request": request}
    return json.loads(instance.one_shot("simulate", stdin=json.dumps(question),
                                        mounts=[(v, "ro") for v in ("registry", "audit", "control")]))


def create_task(instance, body):
    task = instance.grant(number(body.get("repository_id"), 1, 2**53), number(body.get("hours"), 1, 24),
                          operations(body.get("metadata_only")), number(body.get("requests"), 1, 1000))
    return {"task": task}


def revoke(instance, body):
    instance.change({"action": "revoke_task", "task_id": text(body.get("task"))})
    return {"revoked": body["task"]}


def stop(instance, body):
    instance.stop()
    return {"stopped": True}


ROUTES = {"/api/overview": (overview, "viewer"), "/api/simulate": (simulate, "viewer"),
          "/api/task": (create_task, "operator"), "/api/revoke": (revoke, "operator"),
          "/api/stop": (stop, "operator")}


class Page(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, instance, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.instance = instance
        self.tokens = {role: secrets.token_urlsafe(24) for role in ("operator", "viewer")}
        self.lock = threading.Lock()  # One-shot containers share a name.

    @property
    def host(self):
        return f"127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, *arguments):
        pass

    def reply(self, status, content, kind="application/json"):
        self.send_response(status)
        for name, value in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(content))),
                            ("Content-Security-Policy", CSP), ("Cache-Control", "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)

    def role(self):
        given = self.headers.get("Authorization", "").encode("utf-8", "replace")
        for role, token in self.server.tokens.items():
            if hmac.compare_digest(given, ("Bearer " + token).encode()):
                return role
        raise Refused(401, "unknown token")

    def check_host(self):
        if self.headers.get("Host") != self.server.host:  # A rebound DNS name is not this page.
            raise Refused(403, "wrong host")

    def do_GET(self):
        try:
            self.check_host()
            if self.path not in FILES:
                raise Refused(404, "not found")
            name, kind = FILES[self.path]
            self.reply(200, (STATIC / name).read_bytes(), kind)
        except Refused as refused:
            self.reply(refused.status, json.dumps({"error": str(refused)}).encode())

    def do_POST(self):
        try:
            self.check_host()
            if self.headers.get("Origin") not in (None, "http://" + self.server.host):
                raise Refused(403, "wrong origin")
            role = self.role()
            if self.path not in ROUTES:
                raise Refused(404, "not found")
            action, needed = ROUTES[self.path]
            if needed == "operator" and role != "operator":
                raise Refused(403, "the viewer token cannot change anything")
            if self.headers.get_content_type() != "application/json":
                raise Refused(415, "send JSON")
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 <= length <= MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                raise Refused(400, "bad body") from None
            with self.server.lock:
                result = action(self.server.instance, body)
            self.reply(200, json.dumps(dict(result, role=role)).encode())
        except Refused as refused:
            self.reply(refused.status, json.dumps({"error": str(refused)}).encode())
        except SystemExit as stopped:  # How cap.py reports a refusal.
            self.reply(409, json.dumps({"error": str(stopped)}).encode())
        except Exception:  # Details stay out of the browser.
            self.reply(500, json.dumps({"error": "the instance did not answer; is it started?"}).encode())


def tool():
    """deploy/cap.py under another name: `cap` is the package it imports."""
    spec = importlib.util.spec_from_file_location("cap_tool", STATIC.parent / "cap.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="main")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    instance = tool().Instance(args.name)
    instance.require()
    page = Page(instance, args.port)
    for role, token in page.tokens.items():
        print(f"{role:8} http://{page.host}/#{token}")
    print("Ctrl+C to close the page. Do not share these addresses.", flush=True)
    try:
        page.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
