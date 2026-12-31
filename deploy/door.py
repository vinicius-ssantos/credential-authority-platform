#!/usr/bin/env python3
"""The agent's way in: MCP with two tools, list the declared actions and run one.

    door.py --config ACTIONS --stdio
    door.py --config ACTIONS --token-file FILE --listen 127.0.0.1:8600

It runs beside the executor. With --stdio there is no listener and no token: whoever can start it (over SSH, say)
is let in. Over HTTP it is plain, so it listens only on a loopback or private address: put TLS
in front of anything wider than the machine. Whoever holds the token can run every declared action.
"""
import argparse
import hmac
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import executor  # noqa: E402
from cap.common import listen_address  # noqa: E402, after executor has put lab/ first

MAX_BODY = 16 * 1024
TOOLS = [
    {"name": "list_actions", "description": "List the actions the owner declared.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "run_action", "description": "Run one declared action. Returns only its status.",
     "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"],
                     "additionalProperties": False}},
]


def call(actions, name, arguments):
    """Return (text, is_error). `actions` is (directory, config) as the executor loads it."""
    base, config = actions
    if name == "list_actions" and arguments in ({}, None):
        return json.dumps(sorted(config["actions"])), False
    if (name == "run_action" and isinstance(arguments, dict) and set(arguments) == {"name"}
            and isinstance(arguments["name"], str)):
        reply = executor.perform(base, config, arguments["name"])
        return json.dumps(reply), reply["status"] != "done"
    return "unknown tool or invalid arguments", True


def answer(actions, message):
    """The reply to one JSON-RPC message, or None for a notification."""
    if not isinstance(message, dict) or "id" not in message:
        return None
    method, params = message.get("method"), message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                  "serverInfo": {"name": "cap-door", "version": "0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        text, failed = call(actions, params.get("name"), params.get("arguments"))
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": "unknown method"}}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


class Door(HTTPServer):
    """One request at a time, so two runs of an action never overlap."""

    def __init__(self, address, config_file, token):
        super().__init__(address, Handler)
        self.config_file, self.token = config_file, token


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # A silent client cannot hold the door.

    def log_message(self, *args):
        pass

    def reply(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        given = (self.headers.get("Authorization") or "").encode()
        if not hmac.compare_digest(given, b"Bearer " + self.server.token.encode()):
            print("cap-door: refused a request without the token", file=sys.stderr, flush=True)
            return self.reply(401, {"error": "unauthorized"})
        if self.path != "/mcp" or self.headers.get("Origin"):  # A browser has no business here.
            return self.reply(403, {"error": "forbidden"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= MAX_BODY:
                raise ValueError
            message = json.loads(self.rfile.read(length))
        except ValueError:
            return self.reply(400, {"error": "bad request"})
        try:
            # Read every time: what the owner removes stops working without a restart.
            result = answer(executor.load(self.server.config_file), message)
        except SystemExit as refused:
            return self.reply(503, {"error": str(refused)})
        return self.reply(202) if result is None else self.reply(200, result)


def serve_stdio(config_file, lines, out):
    """One JSON-RPC message a line, one reply a line."""
    # Read at most MAX_BODY at a time: a client cannot make the door hold an endless line.
    for line in iter(lambda: lines.readline(MAX_BODY + 1), ""):
        long = len(line) > MAX_BODY
        part = line
        while part and not part.endswith("\n") and long:
            part = lines.readline(MAX_BODY)
        if not line.strip():
            continue
        try:
            if long:
                raise ValueError
            message = json.loads(line)
        except ValueError:
            result = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "bad request"}}
        else:
            try:
                result = answer(executor.load(config_file), message)
            except SystemExit as refused:
                result = {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None,
                          "error": {"code": -32000, "message": str(refused)}}
        if result is not None:
            print(json.dumps(result), file=out, flush=True)


def read_token(path):
    path = Path(path).resolve()
    if path.is_relative_to(executor.ROOT):
        raise SystemExit("cap: keep the token file outside the checkout")
    try:
        token = path.read_text(encoding="utf-8-sig").strip()
    except (OSError, ValueError):
        raise SystemExit("cap: cannot read the token file") from None
    if len(token) < 32 or not token.isascii():
        raise SystemExit("cap: the token needs at least 32 ASCII characters")
    return token


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True)
    parser.add_argument("--token-file")
    parser.add_argument("--stdio", action="store_true")
    parser.add_argument("--listen", default="127.0.0.1:8600")
    args = parser.parse_args(argv)
    executor.load(args.config)  # Refused now rather than at the first request.
    if args.stdio:
        return serve_stdio(args.config, sys.stdin, sys.stdout)
    if not args.token_file:
        parser.error("--token-file is required unless --stdio")
    host, port = listen_address(args.listen).rsplit(":", 1)
    with Door((host, int(port)), args.config, read_token(args.token_file)) as door:
        door.serve_forever()


if __name__ == "__main__":
    main()
