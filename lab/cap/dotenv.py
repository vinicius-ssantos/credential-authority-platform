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


_CLOSES = {'"': re.compile(r'(?:\\.|[^"\\])*"'), "'": re.compile(r"[^']*'")}


def definitions(text):
    """(name, rest of its first line) for each assignment; None for a value that spans lines.

    Lines inside a quoted value are never assignments, whatever they look like.
    """
    lines = iter(text.split("\n"))  # Not splitlines(): other separators may be part of a value.
    for line in lines:
        match = _LINE.fullmatch(line.removesuffix("\r"))
        if not match:
            continue
        name, raw = match.group(1), match.group(2)  # Blanks kept: they tell a comment from a value.
        opening = raw.lstrip(" \t")
        closing = _CLOSES.get(opening[:1])
        if not closing or closing.match(opening, 1):
            yield name, raw
            continue
        rest = opening[1:]
        while not closing.match(rest):
            following = next(lines, None)
            if following is None:
                raise Unreadable(f"{name}: a quote is never closed")
            rest += "\n" + following
        yield name, None


def value_of(name, raw):
    if raw is None:
        raise Unreadable(f"{name}: the quoted value does not end on its line")
    quoted = raw.strip(" \t")
    quote = quoted[:1]
    if quote in ('"', "'"):
        pattern = r'"((?:\\.|[^"\\])*)"' if quote == '"' else r"'([^']*)'"
        found = re.fullmatch(pattern + r"(?:\s+#.*)?", quoted)
        if not found:
            raise Unreadable(f"{name}: the quoted value does not end on its line")
        value = found.group(1)
        if quote == "'":
            return value
        if _INTERPOLATION.search(value):
            raise Unreadable(f"{name}: has $, which may be expanded; put the value in single quotes")
        return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(0)), value)
    value = re.split(r"[ \t]+#", raw, maxsplit=1)[0].strip(" \t")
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
    for name, raw in definitions(text):
        if name in wanted:
            found[name] = raw
    missing = [n for n in names if n not in found]
    if missing:
        raise Unreadable("not in the file: " + ", ".join(missing))
    values = {n: value_of(n, found[n]) for n in names}
    empty = [n for n, v in values.items() if not v]
    if empty:
        raise Unreadable("empty in the file: " + ", ".join(empty))
    return values
