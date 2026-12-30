#!/usr/bin/env python3
"""A declared action for a Kubernetes service: store the delivered values in a Secret and restart it.

    k8s_secret.py --namespace NS --secret NAME [--deployment NAME] --key VARIABLE[=DATAKEY] [...] [--kubectl "..."]

The executor puts the values in this program's environment. They reach kubectl on standard input only, never in
an argument. Give the service a Secret of its own for CAP: keys applied here that a later run does not name are
removed. The values are then stored by the cluster, like any Secret. VARIABLE=DATAKEY names the entry of the
Secret when it is not the variable name, such as a file name. Without --deployment nothing is restarted.
"""
import argparse
import base64
import json
import os
import shlex
import subprocess
import sys

MANAGER = "cap"


def manifest(namespace, name, keys, environment):
    pairs = [(k.partition("=")[0], k.partition("=")[2] or k) for k in keys]
    missing = [variable for variable, _ in pairs if not environment.get(variable)]
    if missing:
        raise SystemExit("cap: no value for " + ", ".join(missing))
    return {"apiVersion": "v1", "kind": "Secret", "type": "Opaque",
            "metadata": {"name": name, "namespace": namespace},
            "data": {entry: base64.b64encode(environment[v].encode()).decode() for v, entry in pairs}}


def main(argv=None, run=subprocess.run):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("namespace", "secret"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--deployment")
    parser.add_argument("--key", action="append", required=True)
    parser.add_argument("--kubectl", default="kubectl")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)
    body = json.dumps(manifest(args.namespace, args.secret, args.key, os.environ))
    kubectl = shlex.split(args.kubectl) + ["--namespace", args.namespace]
    # Server-side apply keeps no copy of the object in an annotation. It never takes over another owner's fields.
    steps = [(["apply", "--server-side", "--field-manager", MANAGER, "--filename", "-"], body)]
    if args.deployment:
        steps += [(["rollout", "restart", "deployment", args.deployment], None),
                  (["rollout", "status", "deployment", args.deployment, f"--timeout={args.timeout}s"], None)]
    for step, stdin in steps:
        done = run(kubectl + step, input=stdin, text=True, capture_output=True, check=False)
        if done.returncode != 0:
            print(f"cap: kubectl {step[0]} {step[1] if step[0] == 'rollout' else ''} failed", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
