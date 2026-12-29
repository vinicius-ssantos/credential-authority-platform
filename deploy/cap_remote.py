#!/usr/bin/env python3
"""Run a program with secrets from a CAP instance on another machine. No Docker is needed here.

    cap_remote.py --identity FILE --server 100.64.0.2:8443 --task TASK --manifest cap.json -- program args

Needs PyJWT and cryptography (see deploy/README.md). Keep the identity file outside any repository.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Ahead of this script's own folder, where cap.py would otherwise hide the cap package.
sys.path.insert(0, str(ROOT / "lab"))
from cap import manifest as manifests  # noqa: E402


def server(value):
    host, separator, port = value.rpartition(":")
    if not (separator and host and port.isdigit() and 0 < int(port) < 65536):
        raise argparse.ArgumentTypeError("use ADDRESS:PORT")
    return host, int(port)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--server", required=True, type=server)
    parser.add_argument("--task", required=True)
    parser.add_argument("--manifest", default="cap.json")
    parser.add_argument("program", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    project, names = manifests.load(args.manifest)
    command = args.program[1:] if args.program[:1] == ["--"] else args.program
    try:
        bundle = json.loads(Path(args.identity).read_text(encoding="utf-8"))
        if not isinstance(bundle, dict):
            raise ValueError
    except (OSError, ValueError):
        raise SystemExit("cap: cannot read the identity file") from None
    try:
        from cap import remote  # Needs the two packages, which only a real request does.
    except ImportError:
        raise SystemExit("cap: install PyJWT and cryptography first (deploy/README.md)") from None
    try:
        values = remote.fetch(bundle, *args.server, args.task, project, names)
    except remote.Refused as refused:
        raise SystemExit(f"cap: refused: {refused}") from None
    return manifests.run_with(command, values)


if __name__ == "__main__":
    sys.exit(main())
