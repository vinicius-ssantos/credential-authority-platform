#!/usr/bin/env python3
"""Run a persistent CAP instance on one machine with Docker.

The default provider is the GitHub emulator, with synthetic data. `--github-app` talks to real GitHub: the
repository's rules allow that only after the owner authorizes it (deploy/README.md).
"""
import argparse
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
from run import VOLUMES, Lab, docker  # noqa: E402

KEPT = tuple(v for v in VOLUMES if v != "restore")  # Everything an instance is, except the unseal share.
ENROLLED = tuple(v for v in KEPT if v != "bao")
GITHUB = "https://api.github.com"


def outside_repository(path):
    path = Path(path).resolve()
    if ROOT == path or ROOT in path.parents:
        raise SystemExit("keep shares, keys and backups outside the repository")
    return path


class Instance(Lab):
    def __init__(self, name, config=None, pem=None, github=False):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", name):
            raise SystemExit("--name must be lower-case letters, digits and hyphens")
        super().__init__(config, pem, GITHUB if github else "http://provider:8081", egress=github)
        self.id = "cap-live-" + name
        self.image = self.id + ":local"

    def exists(self, kind, part):
        return not docker(kind, "inspect", self.name(part), check=False).returncode

    def parts(self):
        return [p for p in ("bao", "provider", "broker") if self.exists("container", p)]

    def volumes(self):
        for volume in KEPT:
            docker("volume", "create", self.name(volume))

    def networks(self):
        for network in ("ingress", "backend"):
            if not self.exists("network", network):
                docker("network", "create", "--internal", self.name(network))
        if self.egress and not self.exists("network", "egress"):
            docker("network", "create", self.name("egress"))

    def one_shot(self, command, stdin=None, extra=(), mounts=()):
        result = self.run("deploy", ["backend"], mounts, ["cap.deploy", command], detach=False, extra=extra,
                          stdin=stdin)
        if result.returncode:
            raise SystemExit("cap: " + (result.stderr.strip().splitlines() or ["failed"])[-1])
        return result.stdout.strip()

    def persist(self, part):
        docker("update", "--restart", "unless-stopped", self.name(part))

    def services(self):
        """Create the long-running containers over volumes that are already enrolled."""
        if not self.egress:
            self.run("provider", ["backend"], [("provider", "ro")], ["cap.provider_stub"], extra=self.environment)
            self.persist("provider")
        self.run("broker", ["ingress", "backend"] + (["egress"] if self.egress else []),
                 [("registry", "ro"), ("broker", "ro"), ("state", "rw"), ("audit", "rw"), ("control", "ro"),
                  ("admin", "ro")],
                 ["cap.broker"], extra=("--env", "BAO_URL=https://bao:8200", "--env", "CAP_RENEW_CUSTODY_TOKEN=1",
                                        "--env", f"PROVIDER_URL={self.api_url}"))
        self.persist("broker")

    def node(self):
        """The custody server. Its TLS files live in the container, so a new one gets a new CA."""
        result = docker("run", "--rm", "--network", "none", self.image,
                        "python", "-m", "cap.custody", "pki-persistent", "bao")
        pki = json.loads(result.stdout)
        self.custody_node("bao", "backend", "bao", pki)
        self.persist("bao")
        return pki["ca"]

    def init(self, share_file):
        share_file = outside_repository(share_file)
        if share_file.exists():
            raise SystemExit("the share file already exists; it is never overwritten")
        if self.exists("volume", "bao"):
            raise SystemExit("this instance already exists; destroy it first")
        self.build()
        self.networks()
        self.volumes()
        self.custody_ca = self.node()
        every = [(v, "rw") for v in ENROLLED]
        share = self.one_shot("enroll-import" if self.pem else "enroll", stdin=self.pem.decode() if self.pem else None,
                              mounts=every, extra=["--env", "CAP_PROVIDER_CONFIG=" + json.dumps(self.config),
                                                   "--env", "CAP_CUSTODY_CA=" + self.custody_ca])
        share_file.write_text(share, encoding="utf-8")
        share_file.chmod(0o600)
        self.services()
        self.ready()

    def ready(self):
        probe = "import socket;socket.create_connection(('127.0.0.1',8080),1)"
        for _ in range(60):
            if not docker("exec", self.name("broker"), "python", "-c", probe, check=False).returncode:
                return
            time.sleep(0.5)
        raise SystemExit("cap: the broker did not start; see docker logs " + self.name("broker"))

    def start(self, share_file):
        if not self.parts():
            raise SystemExit("no such instance; run init")
        for part in self.parts():
            docker("start", self.name(part))
        share = outside_repository(share_file).read_text(encoding="utf-8")
        self.one_shot("unseal", stdin=share, mounts=[("registry", "ro")])
        self.ready()

    def stop(self):
        for part in reversed(self.parts()):
            docker("stop", self.name(part))

    def change(self, change):
        change["expected_version"] = int(self.one_shot("policy-version", mounts=[("registry", "ro")]))
        reply, _ = self.administer(change, subject="owner")
        if "refused" in reply or "version" not in reply:
            raise SystemExit(f"cap: refused: {reply.get('refused')}")
        return reply

    def grant(self, repository_id, hours, operations, budget):
        task = {"id": "task-" + uuid.uuid4().hex[:12], "principal": "agent", "project": "local",
                "environment": "live", "operations": operations, "repository_ids": [repository_id],
                "expires_at": int(time.time() + hours * 3600), "max_operations": budget}
        self.change({"action": "grant_task", "task": task})
        return task["id"]

    def read(self, task, repository_id, path):
        request = {"operation": "repo.read_content" if path else "repo.read_metadata", "repository_id": repository_id}
        if path:
            request["path"] = path
        spec = {"as": "agent", "task": task, "request": request}
        result = self.run("agent", ["ingress"], [("client", "ro")], ["cap.client", json.dumps(spec)], detach=False)
        if result.returncode:
            raise SystemExit("cap: the agent call failed")
        return json.loads(result.stdout)[0]

    def archive(self, mode, stream):
        """A cold copy of every volume. It holds keys (custody stays sealed): protect it like one."""
        mounts = self.mounts([(v, mode) for v in KEPT])
        flags = ["run", "--rm", "--interactive", "--network", "none", "--user", "0", "--cap-drop", "ALL",
                 "--cap-add", "DAC_OVERRIDE", "--cap-add", "CHOWN", "--cap-add", "FOWNER", *mounts, self.image]
        if mode == "ro":
            done = subprocess.run(["docker", *flags, "tar", "-C", "/vol", "-cf", "-", *KEPT], stdout=stream,
                                  check=False, timeout=600)
        else:
            done = subprocess.run(["docker", *flags, "tar", "-C", "/vol", "-xpf", "-"], stdin=stream, check=False,
                                  timeout=600)
        if done.returncode:
            raise SystemExit("cap: archive failed")

    def backup(self, file):
        file = outside_repository(file)
        self.stop()
        with open(file, "xb") as stream:
            file.chmod(0o600)
            self.archive("ro", stream)

    def restore(self, file, share_file):
        """Onto a machine or name with no instance. The custody server gets fresh TLS files."""
        if self.exists("volume", "bao"):
            raise SystemExit("this instance already exists; destroy it first")
        self.build()
        self.networks()
        self.volumes()
        with open(outside_repository(file), "rb") as stream:
            self.archive("rw", stream)
        authority = self.node()
        write = "import sys;open('/vol/registry/custody-ca.crt','w').write(sys.stdin.read())"
        docker("run", "--rm", "--interactive", "--network", "none", *self.mounts([("registry", "rw")]), self.image,
               "python", "-c", write, stdin=authority)
        self.services()
        self.start(share_file)

    def destroy(self):
        for part in ("broker", "provider", "bao", "deploy", "tool", "agent"):
            docker("rm", "--force", "--volumes", self.name(part), check=False)
        for volume in KEPT:
            docker("volume", "rm", "--force", self.name(volume), check=False)
        for network in ("ingress", "backend", "egress"):
            docker("network", "rm", self.name(network), check=False)
        docker("image", "rm", "--force", self.image, check=False)


def github_settings(args):
    if not args.github_app:
        return None, None
    if not args.owner_accepts_unqualified_use:
        raise SystemExit("real credentials are not authorized by the repository rules; see deploy/README.md")
    needed = (args.app_id, args.installation_id, args.key_file, args.repository)
    if not all(needed):
        raise SystemExit("--github-app needs --app-id, --installation-id, --key-file and --repository ID=owner/name")
    repositories = dict(item.split("=", 1) for item in args.repository)
    config = {"app_id": args.app_id, "installation_id": args.installation_id, "repositories": repositories}
    return config, outside_repository(args.key_file).read_bytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="main")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--share-file", required=True)
    init.add_argument("--github-app", action="store_true")
    init.add_argument("--owner-accepts-unqualified-use", action="store_true",
                      help="the owner only, after recording the authorization")
    init.add_argument("--app-id", type=int)
    init.add_argument("--installation-id", type=int)
    init.add_argument("--key-file")
    init.add_argument("--repository", action="append")
    commands.add_parser("start").add_argument("--share-file", required=True)
    commands.add_parser("stop")
    grant = commands.add_parser("grant")
    grant.add_argument("--repository-id", type=int, required=True)
    grant.add_argument("--hours", type=float, default=1)
    grant.add_argument("--operations", type=int, default=50)
    grant.add_argument("--metadata-only", action="store_true")
    commands.add_parser("revoke").add_argument("task")
    read = commands.add_parser("read")
    read.add_argument("--task", required=True)
    read.add_argument("--repository-id", type=int, required=True)
    read.add_argument("--path")
    commands.add_parser("backup").add_argument("file")
    restore = commands.add_parser("restore")
    restore.add_argument("file")
    restore.add_argument("--share-file", required=True)
    commands.add_parser("destroy").add_argument("--yes", action="store_true", required=True)
    args = parser.parse_args(argv)

    github = getattr(args, "github_app", False)
    config, pem = github_settings(args) if args.command == "init" else (None, None)
    if args.command == "init" and not github:
        from_emulator = {"app_id": 424242, "installation_id": 7777,
                         "repositories": {"1001": "cap-lab/cap-sandbox-positive",
                                          "1002": "cap-lab/cap-sandbox-negative"}}
        config = from_emulator
    instance = Instance(args.name, config, pem, github)
    if args.command == "restore":
        # The provider is whatever the backup says.
        with open(outside_repository(args.file), "rb") as stream:
            instance = Instance(args.name, github=not emulator_backup(stream))
    if args.command == "init":
        instance.init(args.share_file)
    elif args.command == "start":
        instance.start(args.share_file)
    elif args.command == "stop":
        instance.stop()
    elif args.command == "grant":
        operations = ["repo.read_metadata"] + ([] if args.metadata_only else ["repo.read_content"])
        print(instance.grant(args.repository_id, args.hours, operations, args.operations))
    elif args.command == "revoke":
        instance.change({"action": "revoke_task", "task_id": args.task})
    elif args.command == "read":
        reply = instance.read(args.task, args.repository_id, args.path)
        print(json.dumps(reply["body"], indent=2))
        return 0 if reply["status"] == 200 else 1
    elif args.command == "backup":
        instance.backup(args.file)
    elif args.command == "restore":
        instance.restore(args.file, args.share_file)
    elif args.command == "destroy":
        instance.destroy()
    return 0


def emulator_backup(stream):
    """Read the provider configuration inside the archive to see which provider it was enrolled with."""
    import tarfile

    with tarfile.open(fileobj=stream) as archive:
        config = json.load(archive.extractfile("registry/provider.json"))
    return config["app_id"] == 424242


if __name__ == "__main__":
    sys.exit(main())
