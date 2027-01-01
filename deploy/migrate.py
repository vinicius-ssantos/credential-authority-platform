#!/usr/bin/env python3
"""Copy the Secrets of the services in this k3s into CAP, without showing a value.

    migrate.py plan                          the Secrets the workloads use, names only
    migrate.py run NAMESPACE/SECRET [...]    or: run all
    migrate.py rotate NAMESPACE/SECRET ENTRY  owner only: a new value, read from standard input
    migrate.py renew                         owner only: new grants for the declared actions

Runs on the cluster's host (docs/security/vps-real-secrets.md, stage C). For each Secret it stores the entries in
CAP, grants their delivery, declares an action that writes them to a Secret named cap-SECRET, runs it and checks
that the copy is identical. The original Secret is never changed and no workload is restarted or repointed.

rotate stores a new value of one entry of a migrated Secret, writes the copy again, restarts the workloads that
name the copy and waits for them. The original keeps the old value.
Values stay in this process and the ones it starts; nothing they print is shown.
"""
import argparse
import base64
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import executor  # noqa: E402  (puts lab/ on the path)
from cap import vault  # noqa: E402

ENDS = "2027-06-30"  # The authorization. A grant never outlives it.
STAGE_B = ("mcp", "cap-repo-research")
PER_DAY = 10
EXCLUDED_NAMESPACES = {"kube-system", "kube-public", "kube-node-lease"}


def referenced(workloads):
    """(namespace, secret) pairs that a workload names, from the cluster's own objects."""
    found = set()
    for item in workloads["items"]:
        spec = item["spec"]
        pod = (spec.get("jobTemplate", {}).get("spec", spec)).get("template", {}).get("spec", {})
        names = [v["secret"]["secretName"] for v in pod.get("volumes", []) if "secret" in v]
        for container in pod.get("containers", []) + pod.get("initContainers", []):
            names += [e["valueFrom"]["secretKeyRef"]["name"] for e in container.get("env", [])
                      if "secretKeyRef" in e.get("valueFrom", {})]
            names += [f["secretRef"]["name"] for f in container.get("envFrom", []) if "secretRef" in f]
        namespace = item["metadata"]["namespace"]
        if namespace not in EXCLUDED_NAMESPACES:
            found.update((namespace, name) for name in names if not name.startswith("cap-"))
    return sorted(found)


def users(workloads, namespace, secret):
    """The workloads of the namespace that name the Secret and can be restarted."""
    found = []
    for item in workloads["items"]:
        kind = item["kind"].lower()
        spec = item["spec"]
        pod = spec.get("template", {}).get("spec", {})
        names = [v["secret"]["secretName"] for v in pod.get("volumes", []) if "secret" in v]
        for container in pod.get("containers", []) + pod.get("initContainers", []):
            names += [e["valueFrom"]["secretKeyRef"]["name"] for e in container.get("env", [])
                      if "secretKeyRef" in e.get("valueFrom", {})]
            names += [f["secretRef"]["name"] for f in container.get("envFrom", []) if "secretRef" in f]
        if item["metadata"]["namespace"] == namespace and secret in names and kind != "cronjob":
            found.append(f"{kind}/{item['metadata']['name']}")
    return sorted(found)


def variables(entries):
    """{CAP name: Secret entry}. A file name such as users.acl is not a variable name."""
    mapping = {}
    for entry in sorted(entries):
        name = re.sub(r"[^A-Za-z0-9_]", "_", entry)
        if not vault.valid_name(name):
            name = "K_" + name
        if not vault.valid_name(name) or name.upper() in {n.upper() for n in mapping}:
            raise Skip(f"no distinct variable name for {entry}")
        mapping[name] = entry
    return mapping


def entries(source):
    """The mapping and the values of an Opaque Secret that CAP can hold."""
    if source.get("type") != "Opaque" or not source.get("data"):
        raise Skip("not an Opaque Secret with entries")
    mapping = variables(source["data"])
    if len(mapping) > vault.MAX_NAMES:
        raise Skip("too many entries")
    values = {}
    for name, entry in mapping.items():
        try:
            values[name] = base64.b64decode(source["data"][entry], validate=True).decode("utf-8")
        except ValueError:
            raise Skip(f"{entry} is not text") from None
        if not vault.valid_value(values[name]):
            raise Skip(f"{entry} is empty, has a NUL or is over {vault.MAX_VALUE} bytes")
    return mapping, values


class Skip(Exception):
    """Why this Secret was not migrated. Never holds a value."""


def same(declared, namespace, secret):
    """`a-b/c` and `a/b-c` make the same action name: refuse to treat one Secret as the other."""
    command = declared["command"]
    held = [command[command.index(flag) + 1] for flag in ("--namespace", "--secret")]
    if held != [namespace, f"cap-{secret}"]:
        raise Skip(f"its name is taken by {held[0]}/{held[1].removeprefix('cap-')}")


class Migration:
    def __init__(self, state, instance, kubectl, run=subprocess.run, perform=executor.perform):
        self.state, self.run, self.perform = Path(state), run, perform
        self.kubectl = kubectl
        self.cap = [sys.executable, "-B", str(HERE / "cap.py"), "--name", instance]

    def call(self, command, stdin=None, step=""):
        done = self.run(command, input=stdin, text=True, capture_output=True, check=False)
        if done.returncode != 0:
            raise Skip(f"{step} failed")  # Its output could carry a value.
        return done.stdout

    def get(self, *what):
        return json.loads(self.call(shlex.split(self.kubectl) + ["get", *what, "-o", "json"], step="kubectl get"))

    def plan(self):
        return referenced(self.get("deployments,statefulsets,daemonsets,cronjobs", "--all-namespaces"))

    def actions(self):
        return json.loads((self.state / "actions.json").read_text(encoding="utf-8"))

    def save(self, config):
        temporary = self.state / "actions.json.new"
        with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as stream:
            json.dump(config, stream)
        os.replace(temporary, self.state / "actions.json")

    def days(self):
        import datetime
        return min((datetime.date.fromisoformat(ENDS) - datetime.date.today()).days, 90)

    def migrate(self, namespace, secret):
        action = f"{namespace}-{secret}"
        if not (vault.valid_project(action) and executor.NAME.fullmatch(action)):
            raise Skip("its name is too long or not usable as a project")
        config = self.actions()
        if action in config["actions"]:
            same(config["actions"][action], namespace, secret)
            raise Skip("already migrated")
        if self.days() < 1:
            raise Skip("the authorization ended")
        return self.adopt(namespace, secret, self.get("secret", secret, "--namespace", namespace), config, write=True)

    def copies(self):
        """Names of the `cap-*` Secrets, without reading any Secret's data."""
        listed = self.call(shlex.split(self.kubectl) + [
            "get", "secrets", "--all-namespaces", "-o",
            'jsonpath={range .items[*]}{.metadata.namespace}/{.metadata.name}{"\\n"}{end}'], step="kubectl get")
        pairs = (tuple(line.partition("/")[::2]) for line in listed.split())
        return sorted((n, s) for n, s in pairs if s.startswith("cap-") and n not in EXCLUDED_NAMESPACES)

    def recover(self, namespace, copy):
        """A new instance takes the values from the copy the services use, never from the original Secret."""
        if (namespace, copy) == STAGE_B:  # Its action and grant are made by vps-owner.sh.
            source = self.get("secret", copy, "--namespace", namespace)
            mapping, values = entries(source)
            self.call(self.cap + ["secret", "import-json", "repo-research"], json.dumps(values), "storing in CAP")
            return len(mapping)
        secret = copy.removeprefix("cap-")
        action = f"{namespace}-{secret}"
        if not (vault.valid_project(action) and executor.NAME.fullmatch(action)):
            raise Skip("its name is too long or not usable as a project")
        config = self.actions()
        if action in config["actions"]:
            same(config["actions"][action], namespace, secret)
            raise Skip("already recovered")
        if self.days() < 1:
            raise Skip("the authorization ended")
        return self.adopt(namespace, secret, self.get("secret", copy, "--namespace", namespace), config, write=False)

    def adopt(self, namespace, secret, source, config, write):
        """Store the entries, grant their delivery and declare the action; with `write`, make the copy too."""
        action = f"{namespace}-{secret}"
        mapping, values = entries(source)
        self.call(self.cap + ["secret", "import-json", action], json.dumps(values), "storing in CAP")
        manifest = self.state / f"{action}.json"
        manifest.write_text(json.dumps({"project": action, "secrets": list(mapping)}), encoding="utf-8")
        task = self.call(self.cap + ["grant", "--secrets-from", str(manifest), "--remote", "--days", str(self.days()),
                                     "--per-day", str(PER_DAY)], step="granting").strip()
        keys = [part for name, entry in mapping.items() for part in ("--key", f"{name}={entry}")]
        config["actions"][action] = {
            "task": task, "manifest": manifest.name, "directory": ".",
            "command": [sys.executable, "-B", str(HERE / "k8s_secret.py"), "--namespace", namespace, "--secret",
                        f"cap-{secret}", "--kubectl", self.kubectl, *keys]}
        if write:
            try:
                if self.perform(self.state, config, action)["status"] != "done":
                    raise Skip("the action did not apply the copy")
                copy = self.get("secret", f"cap-{secret}", "--namespace", namespace)
                if copy.get("data") != source["data"]:
                    raise Skip("the copy differs from the original")
            except BaseException:
                self.call(self.cap + ["revoke", task], step="revoking the unused grant")
                raise
        self.save(config)
        return len(mapping)

    def renew(self):
        """A new grant for each declared action, then the old one is revoked. A grant lasts at most 90 days."""
        if self.days() < 1:
            raise Skip("the authorization ended")
        config = self.actions()
        renewed = []
        for action, declared in sorted(config["actions"].items()):
            manifest = self.state / declared["manifest"]
            task = self.call(self.cap + ["grant", "--secrets-from", str(manifest), "--remote", "--days",
                                         str(self.days()), "--per-day", str(PER_DAY)], step=f"granting {action}").strip()
            old, declared["task"] = declared["task"], task
            self.save(config)  # Before revoking: the action is never left naming a revoked grant.
            self.call(self.cap + ["revoke", old], step=f"revoking the old grant of {action}")
            renewed.append(action)
        return renewed

    def rotate(self, namespace, secret, entry, value):
        action = f"{namespace}-{secret}"
        config = self.actions()
        declared = config["actions"].get(action)
        if not declared:
            raise Skip("not migrated: run it first")
        same(declared, namespace, secret)
        command = declared["command"]
        keys = [command[i + 1].partition("=") for i, part in enumerate(command) if part == "--key"]
        names = {data_key or name: name for name, _, data_key in keys}
        if entry not in names:
            raise Skip("its entries are " + ", ".join(sorted(names)))
        if not vault.valid_value(value):
            raise Skip(f"the value is empty, has a NUL or is over {vault.MAX_VALUE} bytes")
        self.call(self.cap + ["secret", "set", action, names[entry]], value, "storing in CAP")
        if self.perform(self.state, config, action)["status"] != "done":
            raise Skip("CAP holds the new value but the action did not apply it: the services keep the old one")
        copy = self.get("secret", f"cap-{secret}", "--namespace", namespace)
        if copy.get("data", {}).get(entry) != base64.b64encode(value.encode()).decode():
            raise Skip("the copy does not hold the new value: no service was restarted")
        kubectl = shlex.split(self.kubectl) + ["--namespace", namespace, "rollout"]
        found = users(self.get("deployments,statefulsets,daemonsets", "--namespace", namespace), namespace,
                      f"cap-{secret}")
        for workload in found:
            self.call(kubectl + ["restart", workload], step=f"restarting {workload}")
            self.call(kubectl + ["status", workload, "--timeout=240s"], step=f"waiting for {workload}")
        return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", default=str(Path.home() / "cap-vps"))
    parser.add_argument("--name", default="vps")
    parser.add_argument("--kubectl", default="sudo -n k3s kubectl")
    parser.add_argument("command", choices=("plan", "run", "rotate", "renew", "recover"))
    parser.add_argument("targets", nargs="*", help="NAMESPACE/SECRET or all; rotate: NAMESPACE/SECRET ENTRY")
    args = parser.parse_args(argv)
    # vps-owner.sh leaves a docker stand-in here where docker needs sudo.
    os.environ["PATH"] = str(Path(args.state) / "bin") + os.pathsep + os.environ.get("PATH", "")
    migration = Migration(args.state, args.name, args.kubectl)
    if args.command == "rotate":
        if len(args.targets) != 2:
            raise SystemExit("cap: rotate NAMESPACE/SECRET ENTRY, with the value on standard input")
        namespace, _, secret = args.targets[0].partition("/")
        try:
            restarted = migration.rotate(namespace, secret, args.targets[1], sys.stdin.read().removesuffix("\n"))
        except Skip as why:
            print(f"{args.targets[0]}: NOT rotated: {why}")
            return 1
        except Exception as problem:  # The type only: a message could quote a value.
            print(f"{args.targets[0]}: NOT rotated: {type(problem).__name__}")
            return 1
        print(f"{args.targets[0]}: {args.targets[1]} changed; restarted: {', '.join(restarted) or 'nothing'}")
        return 0
    if args.command == "renew":
        try:
            renewed = migration.renew()
        except Skip as why:
            print(f"NOT all renewed: {why}")
            return 1
        print(f"renewed for {migration.days()} days: {', '.join(renewed) or 'nothing'}")
        return 0
    if args.command == "recover":
        return report((f"{n}/{s}", lambda n=n, s=s: f"recovered, {migration.recover(n, s)} entries")
                      for n, s in migration.copies())
    found = migration.plan()
    if args.command == "plan":
        done = migration.actions()["actions"]
        for namespace, secret in found:
            print(f"{namespace}/{secret}" + ("  migrated" if f"{namespace}-{secret}" in done else ""))
        return 0
    wanted = found if args.targets == ["all"] else [tuple(t.partition("/")[::2]) for t in args.targets]
    unknown = [f"{n}/{s}" for n, s in wanted if (n, s) not in found]
    if unknown or not wanted:
        raise SystemExit("cap: name Secrets that a workload uses (see plan), or all: " + " ".join(unknown))
    return report((f"{n}/{s}", lambda n=n, s=s: f"migrated, {migration.migrate(n, s)} entries, copy identical")
                  for n, s in wanted)


def report(steps):
    """Run each step and say how it went, without ever quoting a value."""
    failed, seen = 0, 0
    for label, step in steps:
        seen += 1
        verb = "NOT done"
        try:
            print(f"{label}: {step()}")
        except Skip as why:
            print(f"{label}: {verb}: {why}")
            failed += not str(why).startswith("already")
        except Exception as problem:  # The type only: a message could quote a value.
            print(f"{label}: {verb}: {type(problem).__name__}")
            failed += 1
    print(f"{seen} looked at, {failed} failed")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
