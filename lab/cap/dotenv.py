"""Read chosen variables from a .env file, on the host.

Readers of this format differ, and a changed or stale secret is found only when something stops working. So the
whole file must be plain: blank lines, comments, and one-line NAME=value. Anything else refuses it, rather than
guess which lines another program treats as definitions.
"""
import re
from pathlib import Path

_LINE = re.compile(r"[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_.-]*)[ \t]*=(.*)")
_QUOTED = {'"': re.compile(r'"((?:\\.|[^"\\])*)"'), "'": re.compile(r"'([^']*)'")}
_AFTER_QUOTE = re.compile(r"(?:[ \t]+#.*)?")
_INTERPOLATION = re.compile(r"\$[A-Za-z_{$]")
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}


class Unreadable(Exception):
    """Says where and why, never what it holds."""


def definitions(text):
    """(line number, name, text after =) for each assignment, or Unreadable for a line that is not one."""
    # Not splitlines(): other separators may be part of a value.
    for number, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = None if "\r" in line else _LINE.fullmatch(line)
        if not match:
            raise Unreadable(f"line {number} is not NAME=value on one line")
        name, raw = match.group(1), match.group(2)  # Blanks kept: they tell a comment from a value.
        value = raw.strip(" \t")
        quote = value[:1]
        if quote in _QUOTED:
            found = _QUOTED[quote].match(value)
            # A backslash before a single quote closes it for some readers and not for others.
            if (not found or not _AFTER_QUOTE.fullmatch(value, found.end())
                    or (quote == "'" and found.group(1).endswith("\\"))):
                raise Unreadable(f"line {number} ({name}): the quoted value does not clearly end on its line")
        yield number, name, raw


def value_of(name, raw):
    value = raw.strip(" \t")
    quote = value[:1]
    if quote in _QUOTED:
        value = _QUOTED[quote].match(value).group(1)
        if quote == "'":
            return value
    else:
        value = re.split(r"[ \t]+#", raw, maxsplit=1)[0].strip(" \t")
    if _INTERPOLATION.search(value):
        raise Unreadable(f"{name}: has $, which may be expanded; put the value in single quotes")
    if quote == '"':
        value = re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(0)), value)
    return value


def read(path, names):
    """{name: value} for every wanted name, or Unreadable. The last definition wins, as in Compose."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")  # Newlines as they are.
    except (OSError, UnicodeError):
        raise Unreadable("cannot read the file as UTF-8") from None
    wanted, found = set(names), {}
    for _, name, raw in definitions(text):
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
