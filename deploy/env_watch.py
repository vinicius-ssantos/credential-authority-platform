#!/usr/bin/env python3
"""Find environment files that still hold secrets. Owner only: it reads them. It prints files and names, never values.

    py deploy/env_watch.py FOLDER [--report FILE] [--popup]
    py deploy/env_watch.py FOLDER --report FILE --install     (Windows: run weekly, with a warning window)
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))
from cap import dotenv  # noqa: E402

SECRET = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|_KEY|_PAT(_|$)|AUTHKEY|CREDENTIAL", re.I)
NOT_SECRET = re.compile(r"(_FILE|_PATH|_URL|_URI|_ID|_NAME|_TTL|_SECONDS|_ENABLED|_LIMIT)$", re.I)
PASSWORD_IN_URL = re.compile(r"://[^/\s:@]*:[^/\s@$]+@")
SKIPPED_FOLDERS = {"node_modules", ".git", ".venv", "venv", "dist", "build", "target", "__pycache__"}
TEMPLATE = re.compile(r"(example|sample|template|dist)", re.I)


def secret_names(text):
    """Names, in order, whose value looks like a secret. Lines the parser would refuse are simply skipped."""
    found = {}
    for line in text.lstrip("\ufeff").split("\n"):
        try:
            for _, name, raw in dotenv.definitions(line):
                value = raw.strip(" \t\r").strip("\"'")
                if value.startswith("#") or value.startswith("${"):
                    value = ""
                found[name] = bool(value) and bool(PASSWORD_IN_URL.search(value)
                                                   or (SECRET.search(name) and not NOT_SECRET.search(name)))
        except dotenv.Unreadable:
            continue
    return [name for name, secret in found.items() if secret]


def scan(root):
    results = []
    for folder, folders, files in os.walk(root):
        folders[:] = [f for f in folders if f not in SKIPPED_FOLDERS]
        for name in files:
            if not (name == ".env" or name.startswith(".env.") or name.endswith(".env")) or TEMPLATE.search(name):
                continue
            path = Path(folder) / name
            try:
                names = secret_names(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if names:
                results.append((path, names))
    return sorted(results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--report")
    parser.add_argument("--popup", action="store_true")
    parser.add_argument("--install", action="store_true", help="Windows: schedule this every Monday")
    args = parser.parse_args(argv)
    root = Path(args.folder).resolve()
    if not root.is_dir():
        raise SystemExit(f"env-watch: not a folder: {root}")
    if args.install:
        report = Path(args.report or root / "env-report.txt").resolve()
        command = f'py -B "{Path(__file__).resolve()}" "{root}" --report "{report}" --popup'
        return subprocess.run(["schtasks", "/create", "/f", "/tn", "CAP env watch", "/sc", "weekly", "/d", "MON",
                               "/st", "10:00", "/tr", command], check=False).returncode
    results = scan(root)
    lines = [f"{path}: {' '.join(names)}" for path, names in results]
    text = "\n".join(lines) if lines else "no secrets found in environment files"
    print(text)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8")
    if args.popup and results and os.name == "nt":
        import ctypes
        where = f"\n\nList: {args.report}" if args.report else ""
        ctypes.windll.user32.MessageBoxW(0, f"{len(results)} environment file(s) still hold secrets.{where}",
                                         "CAP", 0x30)
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main())
