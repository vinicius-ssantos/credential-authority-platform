"""Read chosen variables from a .env file, on the host. It refuses what it could read differently from the program
that owns the file, rather than guess: a changed secret would be found only when something stops working.
"""
import re
from pathlib import Path

_LINE = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=(.*)")
_INTERPOLATION = re.compile(r"\$[A-Za-z_{$]")
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}


class Unreadable(Exception):
    """Says which variable and why, never what it holds."""


def value_of(name, raw):
    raw = raw.strip()
    quote = raw[:1]
    if quote in ('"', "'"):
        pattern = r'"((?:\\.|[^"\\])*)"' if quote == '"' else r"'([^']*)'"
        found = re.fullmatch(pattern + r"(?:\s+#.*)?", raw)
        if not found:
            raise Unreadable(f"{name}: the quoted value does not end on its line")
        value = found.group(1)
        if quote == "'":
            return value
        if _INTERPOLATION.search(value):
            raise Unreadable(f"{name}: has $, which may be expanded; put the value in single quotes")
        return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(0)), value)
    value = re.split(r"\s+#", raw, maxsplit=1)[0].rstrip()
    if _INTERPOLATION.search(value):
        raise Unreadable(f"{name}: has $, which may be expanded; put the value in single quotes")
    return value


def read(path, names):
    """{name: value} for every wanted name, or Unreadable. The last definition wins, as in Compose."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        raise Unreadable("cannot read the file as UTF-8") from None
    wanted, found = set(names), {}
    for line in text.splitlines():
        match = _LINE.fullmatch(line)
        if match and match.group(1) in wanted:
            found[match.group(1)] = match.group(2)
    missing = [n for n in names if n not in found]
    if missing:
        raise Unreadable("not in the file: " + ", ".join(missing))
    values = {n: value_of(n, found[n]) for n in names}
    empty = [n for n, v in values.items() if not v]
    if empty:
        raise Unreadable("empty in the file: " + ", ".join(empty))
    return values
