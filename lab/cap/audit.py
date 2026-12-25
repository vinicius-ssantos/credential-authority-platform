"""Hash-chained audit log. It is the source of truth; broker state is a projection of it.

A writer able to rewrite the whole file can forge a consistent chain. Only the
separately stored operator checkpoint detects truncation or rewriting before it.
"""
import hashlib
import json
import os
import time
from pathlib import Path

from .common import Deny

GENESIS = "0" * 64


def _digest(entry):
    return hashlib.sha256(json.dumps(entry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class AuditLog:
    def __init__(self, path):
        self.path = Path(path)

    def entries(self):
        """Return the verified chain; any gap, edit or unreadable state is a refusal."""
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            previous, entries = GENESIS, []
            for number, line in enumerate(lines, 1):
                entry = json.loads(line)
                claimed = entry.pop("hash")
                if entry["seq"] != number or entry["prev"] != previous or claimed != _digest(entry):
                    raise ValueError("chain")
                entry["hash"] = previous = claimed
                entries.append(entry)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise Deny("audit_unverifiable", 503) from None
        return entries

    def append(self, event):
        entries = self.entries()
        entry = dict(event, seq=len(entries) + 1, ts=int(time.time()),
                     prev=entries[-1]["hash"] if entries else GENESIS)
        entry["hash"] = _digest(entry)
        try:
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except OSError:
            raise Deny("audit_unavailable", 503) from None
        return entry
