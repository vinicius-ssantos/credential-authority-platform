"""Test fixture only: read or overwrite the registry to drill rollback and corruption."""
import sys
from pathlib import Path

PATH = Path("/vol/registry/registry.json")

if sys.argv[1] == "read":
    print(PATH.read_text(encoding="utf-8"), end="")
else:
    PATH.write_text(sys.argv[2], encoding="utf-8")
