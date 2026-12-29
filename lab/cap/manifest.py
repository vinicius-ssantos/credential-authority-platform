"""What a program says it needs, and starting it with those values. Runs on the host, without Docker."""
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import vault


def load(path):
    """Names only. The file is repository content, so it grants nothing by itself."""
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        project, names = document["project"], document["secrets"]
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit(f'cap: {path} is not {{"project": "...", "secrets": ["NAME"]}}') from None
    if not (vault.valid_project(project) and isinstance(names, list) and 0 < len(names) <= vault.MAX_NAMES
            and all(vault.valid_name(n) for n in names) and len(set(names)) == len(names)):
        raise SystemExit(f"cap: {path} has an invalid project or variable name")
    return project, names


def run_with(command, values):
    """Start the program with the values in its environment only: nothing is written to disk."""
    if not command:
        raise SystemExit("cap: give the program after --")
    program = shutil.which(command[0]) or command[0]
    try:
        return subprocess.run([program, *command[1:]], env={**os.environ, **values}, check=False).returncode
    except OSError:
        raise SystemExit(f"cap: cannot start {command[0]}") from None
