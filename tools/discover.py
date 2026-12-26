"""Value-free discovery: leaked-secret counts in history and referenced variable names.

Only the repositories named on the command line are read. A matched value never leaves the scanner
container; the report carries counts and names, never paths, source text or commit messages.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.scope import scope as container_scope
from tools.inventory import git

VERSION = "8.30.1"
IMAGE = "zricethezav/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f"
CONFIG = "[extend]\nuseDefault = true\n"
TEMPLATE = "{{ range . }}{{ .RuleID }}\t{{ .Commit }}\t{{ .File }}\n{{ end }}"
LEAKS = 10
NAME = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\Z")
IDENT = "[A-Z][A-Z0-9_]*"
VENDORED = [":(exclude,glob)**/node_modules/**", ":(exclude,glob)**/vendor/**"]
# kind -> (extended regex for git grep, pathspecs)
REFERENCES = {
    "code": (rf"(process\.env(\.|\[[\"'])|os\.environ(\.get\(|\[)[\"']|os\.getenv\([\"']|System\.getenv\(\"){IDENT}", ["."]),
    "workflow-secret": (rf"secrets\.{IDENT}", [":(glob).github/workflows/*"]),
    "workflow-variable": (rf"vars\.{IDENT}", [":(glob).github/workflows/*"]),
    "substitution": (rf"\$\{{{IDENT}", [":(glob)**/*.yml", ":(glob)**/*.yaml"]),
    "example-file": (rf"^(export )?{IDENT}=", [":(glob)**/.env.example", ":(glob)**/.env.sample",
                                              ":(glob)**/.env.template"]),
}
LIMITATIONS = [
    "No finding does not show that no secret exists: rules and the scanner's default path allowlist bound detection.",
    "Commit and tag messages, binary files, submodules, unfetched refs and unreachable objects are not scanned.",
    "Untracked and ignored files, including real .env files, and runtime configuration are not read.",
    "A finding does not show that a credential is valid or what it can access.",
    "Variable names come from recognized syntax only; names without an underscore and computed names are omitted.",
]


class Unsupported(Exception):
    pass


def lines(root, *args):
    result = git(root, *args)
    if result.returncode:
        raise ValueError("git failed")
    return result.stdout.decode("utf-8", "replace").splitlines()


def snapshot(root, stage):
    """Copy the object store into a fresh bare repository that ignores the source's configuration."""
    if not root.is_dir() or root.is_symlink():
        raise Unsupported("unavailable")
    top = git(root, "rev-parse", "--show-toplevel")
    if top.returncode or Path(top.stdout.decode().strip()).resolve() != root.resolve():
        raise Unsupported("unavailable")
    head = lines(root, "rev-parse", "--verify", "HEAD")[0]
    if lines(root, "rev-parse", "--is-shallow-repository") != ["false"]:
        raise Unsupported("unsupported-shallow")
    objects = Path(lines(root, "rev-parse", "--path-format=absolute", "--git-path", "objects")[0])
    if (objects / "info" / "alternates").exists():
        raise Unsupported("unsupported-alternates")
    tips = {head}
    # Git skips a malformed ref with only a warning; treat that, or a missing object, as unreadable history.
    refs = git(root, "for-each-ref", "--format=%(refname)", stderr=subprocess.PIPE)
    if refs.returncode or refs.stderr:
        raise ValueError("unreadable refs")
    for ref in refs.stdout.decode("utf-8", "surrogateescape").splitlines():
        if lines(root, "cat-file", "-t", ref + "^{}") == ["commit"]:
            tips.add(lines(root, "rev-parse", "--verify", ref + "^{}")[0])
    bare = stage / "repo"
    bare.mkdir()
    fmt = "sha1" if len(head) == 40 else "sha256"
    lines(bare, "init", "--bare", "--template=", "--object-format=" + fmt)
    shutil.copytree(objects, bare / "objects", dirs_exist_ok=True)
    return head, sorted(tips), bare


def docker(*args, timeout=1800):
    return subprocess.run(["docker", *args], capture_output=True, timeout=timeout, check=False)


def run_scanner(stage, tips):
    (stage / "config.toml").write_text(CONFIG, encoding="utf-8")
    (stage / "report.tmpl").write_text(TEMPLATE, encoding="utf-8", newline="\n")
    for path in [stage, *stage.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    name = "cap-discover-" + container_scope() + uuid.uuid4().hex[:12]
    create = ["create", "--name", name, "--network", "none", "--cap-drop", "ALL",
              "--security-opt", "no-new-privileges", "--user", "65534:65534",
              "-e", "GIT_CONFIG_COUNT=1", "-e", "GIT_CONFIG_KEY_0=safe.directory", "-e", "GIT_CONFIG_VALUE_0=*",
              IMAGE, "git", "/work/repo", "--config", "/work/config.toml", "--ignore-gitleaks-allow",
              "--redact=100", "--no-banner", "--no-color", "--report-format", "template",
              "--report-template", "/work/report.tmpl", "--report-path", "-", "--exit-code", str(LEAKS),
              "--log-opts=--full-history --diff-merges=separate " + " ".join(tips)]
    if docker(*create).returncode:
        raise ValueError("container setup failed")
    try:
        if docker("cp", str(stage), name + ":/work").returncode:
            raise ValueError("container setup failed")
        done = docker("start", "-a", name)
        return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
    finally:
        remove_container(name)


def remove_container(name):
    """The container holds a copy of the history: an unconfirmed removal must reach the operator."""
    if docker("rm", "-f", name, timeout=120).returncode:
        print(f"container {name} was not removed; remove it: docker rm -f {name}", file=sys.stderr)
        raise Unsupported("cleanup-failed")


def interpret(code, report, log):
    """Turn scanner output into {rule: counts}; anything unexpected is a failure, not a clean result."""
    log_lines = [x for x in re.sub(r"\x1b\[[0-9;]*m", "", log).splitlines() if x.strip()]
    completed = None
    for line in log_lines:
        match = re.match(r"\S+ (INF|WRN) (.*)", line)
        if not match or (match[1] == "WRN" and not re.match(r"leaks found: \d+$", match[2])):
            raise ValueError("unexpected scanner output")
        scanned = re.match(r"(\d+) commits scanned", match[2])
        completed = int(scanned[1]) if scanned else completed
    if code not in (0, LEAKS) or completed is None:
        raise ValueError("scan did not complete")
    found = {}
    for line in filter(None, report.splitlines()):
        rule, commit, path = line.split("\t", 2)
        if not re.fullmatch(r"[a-z0-9-]+", rule):
            raise ValueError("unexpected report line")
        files, commits = found.setdefault(rule, (set(), set()))
        files.add(path)
        commits.add(commit)
    if (code == LEAKS) != bool(found):
        raise ValueError("report does not match exit code")
    return completed, {rule: {"files": len(f), "commits": len(c)} for rule, (f, c) in sorted(found.items())}


def variables(bare, head):
    """Referenced variable names; the patterns stop before any value."""
    found = {}
    for kind, (pattern, paths) in REFERENCES.items():
        result = git(bare, "-c", "core.attributesFile=" + str(bare / "no-attributes"), "grep",
                     "--no-textconv", "-I", "-o", "-z", "-E", "-e", pattern, head, "--", *paths, *VENDORED)
        if result.returncode not in (0, 1):
            raise ValueError("snapshot grep failed")
        for record in result.stdout.split(b"\n"):
            if b"\0" not in record:
                continue
            path, match = record.split(b"\0", 1)
            name = re.search(IDENT + r"(?==?$)", match.decode("ascii", "replace"))
            if name and len(name[0]) <= 64 and NAME.match(name[0]):
                entry = found.setdefault(name[0], {"kinds": set(), "files": set()})
                entry["kinds"].add(kind)
                entry["files"].add(path)
    return [{"name": n, "referencedAs": sorted(e["kinds"]), "files": len(e["files"])}
            for n, e in sorted(found.items())]


def discover(root, name):
    record = {"repository": name, "status": "scan-error", "commit": None}
    try:
        with tempfile.TemporaryDirectory(prefix="cap-discover-") as tmp:
            stage = Path(tmp) / "stage"
            stage.mkdir()
            head, tips, bare = snapshot(root, stage)
            record["commit"] = head
            names = variables(bare, head)
            commits, findings = interpret(*run_scanner(stage, tips))
            record.update(status="scanned", refTips=len(tips), commitsScanned=commits,
                          findings=findings, variables=names)
    except Unsupported as reason:
        record["status"] = str(reason)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass  # status stays scan-error; no partial counts
    return record


def report(repositories):
    return {"schemaVersion": 1, "scanner": {"name": "gitleaks", "version": VERSION, "image": IMAGE},
            "repositories": [discover(path, name) for name, path in repositories],
            "limitations": LIMITATIONS}


def repository(value):
    name, sep, path = value.partition("=")
    if not sep or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name) or not path:
        raise argparse.ArgumentTypeError("expected name=path")
    return name, Path(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", required=True, type=repository, metavar="NAME=PATH")
    result = report(parser.parse_args().repo)
    print(json.dumps(result, indent=2))
    return 0 if all(r["status"] == "scanned" for r in result["repositories"]) else 1


if __name__ == "__main__":
    sys.exit(main())
