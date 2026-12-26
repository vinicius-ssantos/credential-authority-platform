"""Name prefix for this run's disposable resources, so an interrupted run can be swept without touching others."""
import os
import re


def scope():
    value = os.environ.get("CAP_LAB_SCOPE", "")
    if value and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", value):
        raise SystemExit("CAP_LAB_SCOPE must be lower-case letters, digits and hyphens")
    return value + "-" if value else ""
