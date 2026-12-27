"""Admit a commit to a protected branch only with fresh evidence from an automated qualifier.

The qualifier is automation under the same operator: its evidence is not an independent or human review.
`qualify` runs the configured check on the exact commit in a container that never sees the key, then signs.
`hook` is the bare repository's `update` hook; git compares and swaps the branch from the same base.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.scope import scope

SHA = re.compile(r"[0-9a-f]{40}")
ZERO = "0" * 40
MAX_AGE = 3600
CLOCK_SKEW = 60
CHECK_TIMEOUT = 600


class Refused(Exception):
    """A stable reason code."""


def load_config(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if not (set(config) == {"repository", "ref", "public_key", "evidence_dir", "image", "check"}
            and all(isinstance(config[k], str) and config[k] for k in set(config) - {"check"})
            and config["ref"].startswith("refs/heads/")
            and isinstance(config["check"], list) and config["check"]
            and all(isinstance(a, str) for a in config["check"])):
        raise ValueError("gate configuration")
    return config


def run(*command, **kwargs):
    # Anyone who can push a ref can push refs/replace/; every read must see the objects that will be admitted.
    return subprocess.run(command, capture_output=True, check=False,
                          env=dict(os.environ, GIT_NO_REPLACE_OBJECTS="1"), **kwargs)


def git(repository, *arguments):
    done = run("git", "-C", str(repository), *arguments)
    if done.returncode:
        raise Refused("git_failed")
    return done.stdout


def descends(repository, base, head):
    return run("git", "-C", str(repository), "merge-base", "--is-ancestor", base, head).returncode == 0


def statement(config, base, head, now):
    return {"schemaVersion": 1, "kind": "automated", "repository": config["repository"], "ref": config["ref"],
            "base": base, "head": head, "image": config["image"], "check": config["check"],
            "issued_at": int(now), "expires_at": int(now) + MAX_AGE}


def openssl(mode, payload, key, signature=None):
    with tempfile.TemporaryDirectory() as directory:
        message, sealed = Path(directory) / "message", Path(directory) / "signature"
        message.write_bytes(payload)
        command = ["openssl", "pkeyutl", "-rawin", "-in", str(message), "-inkey", str(key)]
        if mode == "sign":
            command += ["-sign", "-out", str(sealed)]
        else:
            sealed.write_bytes(signature)
            command += ["-verify", "-pubin", "-sigfile", str(sealed)]
        if run(*command).returncode:
            raise Refused("bad_signature" if mode == "verify" else "signing_failed")
        return sealed.read_bytes()


def sign(value, private_key):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return {"payload": payload, "signature": openssl("sign", payload.encode(), private_key).hex()}


def verify(envelope, config, base, head, now):
    try:
        payload, signature = envelope["payload"].encode(), bytes.fromhex(envelope["signature"])
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Refused("malformed_evidence") from None
    openssl("verify", payload, config["public_key"], signature)
    value = json.loads(payload)
    expected = statement(config, base, head, 0)
    if set(value) != set(expected) or any(type(value[k]) is not int for k in ("issued_at", "expires_at")):
        raise Refused("malformed_evidence")
    for name, wanted in expected.items():
        if name not in ("issued_at", "expires_at") and value[name] != wanted:
            raise Refused(f"evidence_for_another_{name}")
    if not (value["issued_at"] - CLOCK_SKEW <= now < value["expires_at"]
            and 0 < value["expires_at"] - value["issued_at"] <= MAX_AGE):
        raise Refused("stale_evidence")


def admit(config, repository, ref, old, new, now):
    """The decision of the update hook for one ref."""
    if ref != config["ref"]:
        return
    if not (SHA.fullmatch(old) and SHA.fullmatch(new)) or ZERO in (old, new):
        raise Refused("branch_creation_or_deletion")
    try:
        envelope = json.loads((Path(config["evidence_dir"]) / f"{new}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("unqualified") from None
    verify(envelope, config, old, new, now)
    if not descends(repository, old, new):
        raise Refused("not_fast_forward")


def snapshot(repository, head):
    """A tar of exactly the files in `head`. `git archive` would obey the candidate's export-ignore attributes."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for record in git(repository, "ls-tree", "-r", "-z", "--full-tree", head).split(b"\0")[:-1]:
            metadata, path = record.split(b"\t", 1)
            mode, kind, object_id = metadata.decode().split()
            if kind != "blob":
                raise Refused("unsupported_tree_entry")
            content = git(repository, "cat-file", "blob", object_id)
            entry = tarfile.TarInfo(os.fsdecode(path))
            if mode == "120000":
                entry.type, entry.linkname = tarfile.SYMTYPE, os.fsdecode(content)
                archive.addfile(entry)
            else:
                entry.size, entry.mode = len(content), int(mode[-3:], 8)
                archive.addfile(entry, io.BytesIO(content))
    return buffer.getvalue()


def check_in_container(repository, head, config):
    """Run the configured check on exactly `head`: no network, no key, no host files."""
    name = f"cap-lab-{scope()}gate-{uuid.uuid4().hex[:12]}"
    source = snapshot(repository, head)
    try:
        done = run("docker", "run", "--rm", "-i", "--name", name, "--network", "none", "--read-only",
                   "--user", "10001:10001", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                   "--pids-limit", "128", "--memory", "512m", "--tmpfs", "/src:uid=10001,gid=10001",
                   "--workdir", "/src", "--env", "PYTHONDONTWRITEBYTECODE=1", config["image"],
                   "sh", "-c", 'tar -xf - && exec "$@"', "sh", *config["check"],
                   input=source, timeout=CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        run("docker", "rm", "--force", name)
        raise Refused("check_timed_out") from None
    if done.returncode:
        raise Refused("check_failed")


def qualify(config, repository, head, private_key, check=check_in_container):
    if not SHA.fullmatch(head):
        raise Refused("head_must_be_a_full_commit_id")
    base = git(repository, "rev-parse", "--verify", config["ref"]).decode().strip()
    if not descends(repository, base, head):
        raise Refused("not_fast_forward")
    check(repository, head, config)
    target = Path(config["evidence_dir"]) / f"{head}.json"
    target.write_text(json.dumps(sign(statement(config, base, head, time.time()), private_key)), encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("qualify")
    for name in ("config", "repository", "head", "key"):
        one.add_argument("--" + name, required=True)
    hook = commands.add_parser("hook")
    for name in ("config", "ref", "old", "new"):
        hook.add_argument(name)
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        if args.command == "hook":
            admit(config, os.getcwd(), args.ref, args.old, args.new, time.time())
        else:
            print(qualify(config, args.repository, args.head, args.key))
    except Refused as refusal:
        print(f"gate refused: {refusal}", file=sys.stderr)
        return 1
    except Exception as error:  # Anything unexpected is a refusal too.
        print(f"gate refused: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
