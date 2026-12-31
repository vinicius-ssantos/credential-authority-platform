#!/usr/bin/env python3
"""Run a persistent CAP instance on one machine with Docker.

By default the provider is the GitHub emulator, with synthetic data. `--github-app` is the owner's read-only
pilot (docs/security/pilot-real-use.md): only the owner runs it, within the limits written there.
"""
import argparse
import contextlib
import getpass
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
from cap import dotenv, manifest as manifests, pilot, vault  # noqa: E402
from cap.common import listen_address  # noqa: E402
from run import VOLUMES, Lab, create_network, docker  # noqa: E402

KEPT = tuple(v for v in VOLUMES if v != "restore")  # Everything an instance is, except the unseal share.
ENROLLED = tuple(v for v in KEPT if v != "bao")
EMULATOR = {"app_id": 424242, "installation_id": 7777,
            "repositories": {"1001": "cap-lab/cap-sandbox-positive", "1002": "cap-lab/cap-sandbox-negative"}}


def outside_repository(path):
    path = Path(path).resolve()
    if ROOT == path or ROOT in path.parents:
        raise SystemExit("keep shares, keys and backups outside the repository")
    return path


def create_private(path):
    """New file, owner-only from the first byte; never overwrites."""
    try:
        return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")
    except FileExistsError:
        raise SystemExit(f"{path.name} already exists; it is never overwritten") from None


EMULATOR_URL = "http://provider:8081"


def require_open(config):
    if config.get("pilot") and time.time() >= pilot.END:
        raise SystemExit("cap: the pilot ended on 2027-06-30; destroy the instance and delete the App key")


class Instance(Lab):
    def __init__(self, name, config=None, pem=None):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", name):
            raise SystemExit("--name must be lower-case letters, digits and hyphens")
        config = config or EMULATOR
        api_url = config.get("api_url", EMULATOR_URL)
        if api_url not in (EMULATOR_URL, pilot.GITHUB):
            raise SystemExit("cap: unknown provider")
        if api_url == pilot.GITHUB and name != "pilot":  # Here, so that restore obeys it too.
            raise SystemExit("cap: the pilot allows one instance, named pilot (--name pilot)")
        super().__init__(config, pem, api_url, egress=api_url == pilot.GITHUB)
        self.id = "cap-live-" + name
        self.image = self.id + ":local"

    def exists(self, kind, part):
        return not docker(kind, "inspect", self.name(part), check=False).returncode

    def parts(self):
        return [p for p in ("bao", "provider", "broker", "relay") if self.exists("container", p)]

    def require(self):
        if not self.parts():
            name = self.id.removeprefix("cap-live-")
            raise SystemExit(f"cap: there is no instance named {name}; run init, or pass the --name you used "
                             "(the pilot is --name pilot)")

    def volumes(self):
        for volume in KEPT:
            docker("volume", "create", self.name(volume))

    def networks(self):
        for network in ("ingress", "backend"):
            if not self.exists("network", network):
                create_network(self.name(network), internal=True)
        if self.egress and not self.exists("network", "egress"):
            create_network(self.name("egress"), internal=False)

    def one_shot(self, command, stdin=None, extra=(), mounts=(), networks=("backend",), module="cap.deploy"):
        result = self.run("deploy", list(networks), mounts, [module, command], detach=False, extra=extra,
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
        output = create_private(share_file)  # Before enrolling: a share with nowhere to go would be lost.
        with self.all_or_nothing(share_file):
            with output:
                self.build()
                self.networks()
                self.volumes()
                self.custody_ca = self.node()
                every = [(v, "rw") for v in ENROLLED]
                share = self.one_shot("enroll-import" if self.pem else "enroll", mounts=every,
                                      stdin=self.pem.decode() if self.pem else None,
                                      extra=[*self.environment, "--env", "CAP_CUSTODY_CA=" + self.custody_ca])
                output.write(share.encode())
            self.services()
            self.ready()
            if self.config.get("pilot"):
                self.one_shot("verify-app", mounts=[("registry", "ro"), ("broker", "ro")],
                              networks=["backend"] + (["egress"] if self.egress else []),
                              extra=["--env", f"PROVIDER_URL={self.api_url}"])

    @contextlib.contextmanager
    def all_or_nothing(self, *created):
        """For an instance that did not exist: a failure leaves no half of it, no copy of a key, no new file."""
        try:
            yield
        except BaseException:
            self.destroy()
            for file in created:
                file.unlink(missing_ok=True)
            raise

    def enrolled_config(self):
        return json.loads(self.one_shot("provider-config", mounts=[("registry", "ro")]))

    def ready(self):
        probe = "import socket;socket.create_connection(('127.0.0.1',8080),1)"
        for _ in range(60):
            if not docker("exec", self.name("broker"), "python", "-c", probe, check=False).returncode:
                return
            time.sleep(0.5)
        raise SystemExit("cap: the broker did not start; see docker logs " + self.name("broker"))

    def start(self, share_file):
        require_open(self.enrolled_config())
        for part in self.parts():
            docker("start", self.name(part))
        share = outside_repository(share_file).read_text(encoding="utf-8")
        self.one_shot("unseal", stdin=share, mounts=[("registry", "ro")])
        self.ready()

    def stop(self):
        for part in reversed(self.parts()):
            docker("stop", self.name(part))

    def upgrade(self):
        """Run this checkout's code in place: the volumes and the unsealed custody server are left as they are."""
        self.build()  # First: if it fails, the running broker is untouched.
        for part in ("broker", "provider"):
            docker("rm", "--force", self.name(part), check=False)
        self.services()
        self.ready()
        self.checkpoint()

    def change(self, change):
        change["expected_version"] = int(self.one_shot("policy-version", mounts=[("registry", "ro")]))
        reply, _ = self.administer(change, subject="owner")
        if "refused" in reply or "version" not in reply:
            raise SystemExit(f"cap: refused: {reply.get('refused')}")
        return reply

    def checkpoint(self):
        """Remember the head of the delivery log where the broker cannot write: earlier entries cannot change."""
        try:
            self.one_shot("checkpoint", module="cap.recovery", mounts=[("audit", "ro"), ("control", "rw")])
        except SystemExit:
            raise SystemExit("cap: checkpoint refused: the delivery log does not verify or lost what was seen") from None

    def revoke_all(self):
        """Revoke every task that is still usable and return their ids."""
        listed = json.loads(self.one_shot("overview", mounts=[("registry", "ro"), ("audit", "ro")]))["tasks"]
        live = [t["id"] for t in listed if not t["revoked"] and t["expires_at"] > time.time()]
        for task in live:
            self.change({"action": "revoke_task", "task_id": task})
        return live

    def secret(self, action, project, name=None, value=None, values=None):
        if self.enrolled_config().get("pilot"):
            raise SystemExit("cap: the pilot has no secret store")
        request = {"project": project, **({"name": name} if name else {}), **({"value": value} if value else {}),
                   **({"values": values} if values else {})}
        return self.one_shot(action, stdin=json.dumps(request), module="cap.vault",
                             mounts=[("registry", "ro"), ("operator", "ro"), ("admin", "rw")])

    def listen(self, address):
        """Publish the broker to other machines, through a relay that holds nothing."""
        if self.enrolled_config().get("pilot"):
            raise SystemExit("cap: the pilot is local only")
        docker("rm", "--force", self.name("relay"), check=False)
        if not self.exists("network", "front"):
            create_network(self.name("front"), internal=False)
        try:
            self.run("relay", ["front", "ingress"], [], ["cap.relay"], extra=("--publish", f"{address}:8080"))
        except RuntimeError:
            docker("rm", "--force", self.name("relay"), check=False)
            raise SystemExit(f"cap: cannot listen on {address}: is that address up and the port free?") from None
        self.persist("relay")

    def unlisten(self):
        docker("rm", "--force", self.name("relay"), check=False)
        docker("network", "rm", self.name("front"), check=False)

    def contain_remote(self, disable):
        """A leaked remote identity is refused from the next request on, whatever it was granted."""
        result = self.run("deploy", ["backend"], [("control", "rw")],
                          ["cap.recovery", "contain" if disable else "release", "remote"], detach=False)
        if result.returncode:
            raise SystemExit("cap: not changed")

    def export_identity(self):
        """The remote client's certificate and keys, once, for the owner to carry to the other machine."""
        return self.one_shot("remote-identity", mounts=[("registry", "ro"), ("client", "ro")],
                             extra=("--log-driver", "none"))

    def grant(self, repository_id, hours, operations, budget, secrets=None, principal="agent", per_day=None,
              token_permissions=None):
        config = self.enrolled_config()
        require_open(config)
        if token_permissions and not config.get("token_delivery"):
            raise SystemExit("cap: this instance does not deliver tokens")
        if secrets and config.get("pilot"):
            raise SystemExit("cap: the pilot has no secret store")
        if per_day and config.get("pilot"):
            raise SystemExit("cap: the pilot has no standing delegation")
        expires = int(time.time() + hours * 3600)
        if config.get("pilot"):
            expires = min(expires, pilot.END)
        task = {"id": "task-" + uuid.uuid4().hex[:12], "principal": principal, "project": "local",
                "environment": "live", "operations": operations,
                "repository_ids": [repository_id] if repository_id else [], **({"secrets": secrets} if secrets else {}),
                "expires_at": expires, "max_operations": 0 if per_day else budget,
                **({"per_day": per_day} if per_day else {}),
                **({"token_permissions": token_permissions} if token_permissions else {})}
        self.change({"action": "grant_task", "task": task})
        self.checkpoint()
        return task["id"]

    def fetch(self, task, request):
        """A result that carries a credential, over a container whose output Docker does not keep."""
        spec = {"as": "agent", "task": task, "request": request}
        result = self.run("agent", ["ingress"], [("client", "ro")], ["cap.client", json.dumps(spec)], detach=False,
                          extra=("--log-driver", "none"))
        if result.returncode:
            raise SystemExit("cap: the delivery call failed")
        reply = json.loads(result.stdout)[0]
        if reply["status"] != 200:
            raise SystemExit(f"cap: refused: {reply['body'].get('reason')}")
        return reply["body"]["result"]

    def deliver(self, task, project, names):
        return self.fetch(task, {"operation": "secrets.read", "project": project, "names": names})["values"]

    def token(self, task, repository_id):
        return self.fetch(task, {"operation": "token.issue", "repository_id": repository_id})["token"]

    def read(self, task, repository_id, path, issues=False, number=None):
        request = {"operation": "repo.read_content" if path else "repo.read_metadata", "repository_id": repository_id}
        if path:
            request["path"] = path
        if issues:
            request["operation"] = "repo.list_issues"
        if number is not None:
            request.update(operation="repo.read_issue", number=number)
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
        self.checkpoint()  # Refuses, and writes no backup, if the log no longer holds what was seen.
        with create_private(file) as stream:
            self.archive("ro", stream)

    def restore(self, file, share_file, keep_grants=False):
        """Onto a machine or name with no instance. The custody server gets fresh TLS files."""
        if self.exists("volume", "bao"):
            raise SystemExit("this instance already exists; destroy it first")
        with self.all_or_nothing():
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
            # A backup knows nothing of what was revoked or deleted after it.
            revoked = [] if keep_grants else self.revoke_all()
        print("cap: restored. Secrets deleted or changed after this backup are back as they were.", file=sys.stderr)
        print("cap: grants of the backup are still valid: revoke the ones you revoked later." if keep_grants else
              f"cap: revoked {len(revoked)} task(s) of the backup; grant again what you still need.", file=sys.stderr)

    def destroy(self):
        for part in ("relay", "broker", "provider", "bao", "deploy", "tool", "agent"):
            docker("rm", "--force", "--volumes", self.name(part), check=False)
        for volume in KEPT:
            docker("volume", "rm", "--force", self.name(volume), check=False)
        for network in ("front", "ingress", "backend", "egress"):
            docker("network", "rm", self.name(network), check=False)
        docker("image", "rm", "--force", self.image, check=False)


def backup_config(file):
    """The provider configuration inside a backup: the restored instance talks to the same one."""
    with tarfile.open(file) as archive:
        return json.load(archive.extractfile("registry/provider.json"))


def pilot_settings(args):
    needed = (args.app_id, args.installation_id, args.key_file, args.repository)
    if not all(needed):
        raise SystemExit("--github-app needs --app-id, --installation-id, --key-file and --repository ID=owner/name")
    if not args.rehearsal and args.name != "pilot":
        raise SystemExit("the pilot allows one instance, named pilot (--name pilot)")
    try:
        repositories = {str(int(i)): name for i, name in (item.split("=", 1) for item in args.repository)}
    except ValueError:
        raise SystemExit("--repository takes ID=owner/name") from None
    if len(repositories) != len(args.repository) or len(repositories) > pilot.MAX_REPOSITORIES:
        raise SystemExit("the pilot allows one to three different repositories")
    config = {"app_id": args.app_id, "installation_id": args.installation_id, "repositories": repositories,
              "pilot": True, **({"token_delivery": True} if args.token_delivery else {}), "api_url": EMULATOR_URL if args.rehearsal else pilot.GITHUB}
    if args.rehearsal:
        config["installed_repository_ids"] = [int(i) for i in repositories
                                              if int(i) != args.rehearsal_not_installed]
    require_open(config)
    return config, outside_repository(args.key_file).read_bytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="main")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--share-file", required=True)
    init.add_argument("--github-app", action="store_true", help="the owner only: the read-only pilot")
    init.add_argument("--token-delivery", action="store_true",
                      help="with --github-app: let tasks hand short-lived tokens to the owner's programs")
    init.add_argument("--rehearsal", action="store_true", help="the pilot's path against the emulator")
    init.add_argument("--rehearsal-not-installed", type=int, help=argparse.SUPPRESS)
    init.add_argument("--app-id", type=int)
    init.add_argument("--installation-id", type=int)
    init.add_argument("--key-file")
    init.add_argument("--repository", action="append")
    commands.add_parser("start").add_argument("--share-file", required=True)
    commands.add_parser("stop")
    grant = commands.add_parser("grant")
    target = grant.add_mutually_exclusive_group(required=True)
    target.add_argument("--repository-id", type=int)
    target.add_argument("--secrets-from", help="a manifest: grant delivery of the names in it")
    grant.add_argument("--hours", type=float, default=1)
    grant.add_argument("--days", type=int, help="a standing delegation, up to 90 days; needs --per-day")
    grant.add_argument("--per-day", type=int, help="requests a standing delegation allows in 24 hours")
    grant.add_argument("--operations", type=int, default=50)
    scope = grant.add_mutually_exclusive_group()
    scope.add_argument("--metadata-only", action="store_true")
    scope.add_argument("--issues", action="store_true", help="read issues instead of files")
    scope.add_argument("--token", action="append", choices=["contents:read", "issues:read"],
                       help="let a program receive a GitHub token of at most one hour with this permission")
    grant.add_argument("--remote", action="store_true", help="for the client on another machine")
    remote = commands.add_parser("remote").add_subparsers(dest="action", required=True)
    remote.add_parser("listen").add_argument("--address", required=True, help="private IPv4:PORT, never public")
    remote.add_parser("close")
    remote.add_parser("disable", help="refuse the remote identity, for a leaked identity file")
    remote.add_parser("enable")
    remote.add_parser("export").add_argument("file")
    secret = commands.add_parser("secret").add_subparsers(dest="action", required=True)
    for action in ("set", "delete", "list"):
        sub = secret.add_parser(action)
        sub.add_argument("project")
        if action != "list":
            sub.add_argument("variable")
    sub = secret.add_parser("import-json", help="store {NAME: value} read from standard input")
    sub.add_argument("project")
    sub = secret.add_parser("import", help="store the names a manifest lists, reading them from a .env file")
    sub.add_argument("--manifest", default="cap.json")
    sub.add_argument("--from", dest="source", required=True, help="the file is read, never changed")
    run = commands.add_parser("run", help="run a program with its secrets: run --task T -- program args")
    run.add_argument("--task", required=True)
    run.add_argument("--manifest", default="cap.json")
    run.add_argument("program", nargs=argparse.REMAINDER)
    for command, text in (("token", "run a program with GITHUB_TOKEN: token --task T --repository-id N -- program"),
                          ("git-credential", "a git credential helper that asks for a new token each time")):
        sub = commands.add_parser(command, help=text)
        sub.add_argument("--task", required=True)
        sub.add_argument("--repository-id", type=int, required=True)
        sub.add_argument("program" if command == "token" else "action", nargs=argparse.REMAINDER if command == "token" else None)
    commands.add_parser("revoke").add_argument("task")
    read = commands.add_parser("read")
    read.add_argument("--task", required=True)
    read.add_argument("--repository-id", type=int, required=True)
    what = read.add_mutually_exclusive_group()
    what.add_argument("--path")
    what.add_argument("--issues", action="store_true", help="list open issues")
    what.add_argument("--issue", type=int, help="read one issue")
    commands.add_parser("backup").add_argument("file")
    restore = commands.add_parser("restore")
    restore.add_argument("file")
    restore.add_argument("--share-file", required=True)
    restore.add_argument("--keep-grants", action="store_true",
                         help="keep the backup's grants usable; by default they are all revoked")
    commands.add_parser("upgrade", help="run this checkout's code on the existing instance")
    commands.add_parser("destroy").add_argument("--yes", action="store_true", required=True)
    args = parser.parse_args(argv)

    config, pem = None, None
    if args.command == "init" and args.github_app:
        config, pem = pilot_settings(args)
    elif args.command == "restore":
        config = backup_config(outside_repository(args.file))
        require_open(config)
    elif args.command == "backup":
        outside_repository(args.file)  # Refused before Docker is touched.
    if args.command == "grant" and args.days is not None:
        args.hours = args.days * 24
    instance = Instance(args.name, config, pem)
    if args.command not in ("init", "restore", "destroy"):
        instance.require()
    if args.command == "init":
        instance.init(args.share_file)
    elif args.command == "start":
        instance.start(args.share_file)
    elif args.command == "stop":
        instance.stop()
    elif args.command == "secret" and args.action == "import":
        project, names = manifests.load(args.manifest)
        try:
            values = dotenv.read(args.source, names)
        except dotenv.Unreadable as problem:
            raise SystemExit(f"cap: {problem}; nothing was stored") from None
        instance.secret("import", project, values=values)
        print(f"stored {len(names)} in {project}: " + " ".join(names))
    elif args.command == "secret" and args.action == "import-json":
        try:
            values = json.load(sys.stdin)
            if not (isinstance(values, dict) and values and all(vault.valid_value(v) for v in values.values())):
                raise ValueError
        except ValueError:  # Its message could quote the input.
            raise SystemExit("cap: give {NAME: value} on standard input; nothing was stored") from None
        instance.secret("import", args.project, values=values)
        print(f"stored {len(values)} in {args.project}: " + " ".join(values))
    elif args.command == "secret":
        value = None
        if args.action == "set":  # Never an argument: it would stay in the shell history and process list.
            value = (getpass.getpass(f"value of {args.variable}: ") if sys.stdin.isatty()
                     else sys.stdin.read().removesuffix("\n"))
            if not vault.valid_value(value):
                raise SystemExit(f"cap: a value has 1 to {vault.MAX_VALUE} bytes and no NUL")
        output = instance.secret(args.action, args.project, getattr(args, "variable", None), value)
        print("\n".join(json.loads(output)) if args.action == "list" else output)
    elif args.command == "run":
        project, names = manifests.load(args.manifest)
        command = args.program[1:] if args.program[:1] == ["--"] else args.program
        return manifests.run_with(command, instance.deliver(args.task, project, names))
    elif args.command == "token":
        command = args.program[1:] if args.program[:1] == ["--"] else args.program
        if not command:
            raise SystemExit("cap: name the program after --")
        return manifests.run_with(command, {"GITHUB_TOKEN": instance.token(args.task, args.repository_id)})
    elif args.command == "git-credential":
        # git writes what it wants on standard input. Only github.com over HTTPS is answered; store and erase are not.
        wanted = dict(line.split("=", 1) for line in sys.stdin.read().splitlines() if "=" in line)
        if args.action == "get" and (wanted.get("protocol"), wanted.get("host")) == ("https", "github.com"):
            print("username=x-access-token\npassword=" + instance.token(args.task, args.repository_id))
    elif args.command == "remote" and args.action == "listen":
        instance.listen(listen_address(args.address))
    elif args.command == "remote" and args.action in ("disable", "enable"):
        instance.contain_remote(args.action == "disable")
    elif args.command == "remote" and args.action == "close":
        instance.unlisten()
    elif args.command == "remote":
        bundle = instance.export_identity()
        with create_private(outside_repository(args.file)) as stream:
            stream.write(bundle.encode())
    elif args.command == "grant" and (args.days is None) != (args.per_day is None):
        raise SystemExit("cap: a standing delegation needs both --days and --per-day")
    elif args.command == "grant" and args.secrets_from:
        project, names = manifests.load(args.secrets_from)
        references = [f"{project}/{n}" for n in names]
        print("granting delivery of: " + ", ".join(references), file=sys.stderr)
        print(instance.grant(None, args.hours, ["secrets.read"], args.operations, references,
                             "remote" if args.remote else "agent", args.per_day))
    elif args.command == "grant":
        if args.remote:
            raise SystemExit("cap: the remote client is for --secrets-from only")
        operations = ["repo.read_metadata"] + ([] if args.metadata_only else ["repo.read_content"])
        path = "" if args.metadata_only else " --path FILE"  # A metadata-only task may not read content.
        if args.issues:
            operations, path = ["repo.list_issues", "repo.read_issue"], " --issues"
        if args.token:
            operations, path = ["token.issue"], ""
        task = instance.grant(args.repository_id, args.hours, operations, args.operations, per_day=args.per_day,
                              token_permissions=args.token)
        print(task)
        use = "token" if args.token else "read"
        print(f"{use} with: --name {args.name} {use} --task {task} --repository-id {args.repository_id}"
              + (" -- PROGRAM" if args.token else path), file=sys.stderr)
    elif args.command == "revoke":
        instance.change({"action": "revoke_task", "task_id": args.task})
        instance.checkpoint()
    elif args.command == "read":
        reply = instance.read(args.task, args.repository_id, args.path, args.issues, args.issue)
        print(json.dumps(reply["body"], indent=2))
        return 0 if reply["status"] == 200 else 1
    elif args.command == "backup":
        instance.backup(args.file)
    elif args.command == "restore":
        instance.restore(args.file, args.share_file, args.keep_grants)
    elif args.command == "upgrade":
        if instance.enrolled_config().get("pilot"):
            raise SystemExit("cap: recreate a pilot instead")
        instance.upgrade()
    elif args.command == "destroy":
        instance.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
