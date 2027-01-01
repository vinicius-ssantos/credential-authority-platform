#!/usr/bin/env python3
"""Move one project's secrets into CAP. Owner only: it handles the values and the unseal share.

    py deploy/add_project.py PROJECT_FOLDER

1. Lists the names in .env that look like secrets and stores them in CAP, after an encrypted copy of the file.
2. Only for a running Docker Compose project: empties those values and recreates the services through CAP. The file
   stays empty only if every container receives exactly the variables it had before; otherwise it is put back.
"""
import argparse
import getpass
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lab"))
from env_watch import secret_names  # noqa: E402

COMPOSE_FILES = ("compose/docker-compose.yml", "docker-compose.yml", "docker-compose.yaml", "compose.yaml",
                 "compose.yml")
GPG = r"C:\Program Files\Git\usr\bin\gpg.exe"


def say(text):
    print(text, flush=True)


def blank(data, names):
    """The same bytes with those values emptied."""
    for name in names:
        pattern = rb"(?m)^((?:\xef\xbb\xbf)?[ \t]*(?:export[ \t]+)?" + re.escape(name.encode()) + rb"[ \t]*=)[^\r\n]*"
        data = re.sub(pattern, rb"\1", data)
    return data


def docker(*arguments, cwd=None):
    result = subprocess.run(["docker", *arguments], cwd=cwd, capture_output=True, text=True, timeout=900)
    return result.returncode, result.stdout


def compose_arguments(folder):
    found = [f for f in COMPOSE_FILES if (folder / f).is_file()]
    if not found:
        return None
    extra = ["-f", COMPOSE_FILES[0]] if found[0] == COMPOSE_FILES[0] else []
    return ["compose", "--profile", "*", *extra, "--env-file", ".env"]


def running_services(compose, folder):
    code, output = docker(*compose, "ps", "--services", "--filter", "status=running", cwd=folder)
    return output.split() if code == 0 else []


def container_variables(compose, folder, services):
    """Compared in memory only. Never printed."""
    found = []
    for service in services:
        for container in docker(*compose, "ps", "-q", service, cwd=folder)[1].split():
            variables = json.loads(docker("inspect", "--format", "{{json .Config.Env}}", container)[1])
            found.append((service, sorted(variables)))
    return sorted(found)


def gpg_copy(gpg, source, folder):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"env-{source.parent.name}-{time.strftime('%Y%m%d-%H%M%S')}.gpg"
    say("Choose a passphrase for the encrypted copy and keep it in your password manager.")
    if subprocess.run([gpg, "--no-symkey-cache", "-c", "-o", str(target), str(source)]).returncode:
        raise SystemExit("add-project: no encrypted copy; nothing was changed")
    with tempfile.TemporaryDirectory() as directory:
        check = Path(directory) / "check"
        done = subprocess.run([gpg, "--no-symkey-cache", "-d", "-o", str(check), str(target)])
        if done.returncode or check.read_bytes() != source.read_bytes():
            raise SystemExit("add-project: the copy does not open; nothing was changed")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--name", default="infra", help="the CAP instance")
    parser.add_argument("--project", help="name in CAP; default: the folder's name")
    parser.add_argument("--local", help="where manifests are kept; default: cap-local beside the CAP checkout")
    parser.add_argument("--backups", default=str(Path.home() / "cap-backups"))
    parser.add_argument("--gpg", default=GPG if Path(GPG).is_file() else "gpg")
    parser.add_argument("--runner-pattern", default="^github-.*runner", help="CI containers paused meanwhile")
    args = parser.parse_args(argv)

    folder = Path(args.folder).resolve()
    source = folder / ".env"
    if not source.is_file():
        raise SystemExit(f"add-project: no .env in {folder}")
    original = source.read_bytes()
    names = secret_names(original.decode("utf-8", errors="replace"))
    if not names:
        say("add-project: no secret with a value in .env; nothing to do")
        return 0
    project = args.project or re.sub(r"[^a-z0-9-]+", "-", folder.name.lower()).strip("-")
    local = Path(args.local) if args.local else HERE.parent.parent / "cap-local"
    local.mkdir(parents=True, exist_ok=True)
    manifest = local / f"{project}.json"

    compose = compose_arguments(folder)
    services = running_services(compose, folder) if compose else []
    say(f"project {project}: " + " ".join(names))
    say("will recreate and test: " + (" ".join(services) if services else
                                      "nothing (no running Compose service): values are stored, .env is not changed"))
    if input("Continue? y/n ").strip().lower() != "y":
        return 1
    share = getpass.getpass(f"unseal share of '{args.name}': ").strip()
    copy = gpg_copy(args.gpg, source, Path(args.backups))
    say(f"encrypted copy: {copy}")

    before = None
    if services:
        if docker(*compose, "up", "-d", "--force-recreate", "--no-deps", "--wait", *services, cwd=folder)[0]:
            raise SystemExit("add-project: the services do not start even without CAP; .env was not changed")
        before = container_variables(compose, folder, services)

    def cap(*arguments, **kwargs):
        return subprocess.run([sys.executable, "-B", str(HERE / "cap.py"), "--name", args.name, *arguments], **kwargs)

    manifest.write_text(json.dumps({"project": project, "secrets": names}), encoding="utf-8")
    listed = docker("ps", "--filter", "status=running", "--format", "{{.Names}}")[1].split()
    paused = [n for n in listed if re.search(args.runner_pattern, n)]
    if paused and docker("pause", *paused)[0]:
        raise SystemExit("add-project: cannot pause the CI runners; stop them and run again")
    passed, stopped, emptied = False, False, False
    try:
        with tempfile.TemporaryDirectory() as directory:
            share_file = Path(directory) / "share"
            share_file.write_text(share, encoding="utf-8")
            if cap("start", "--share-file", str(share_file)).returncode:
                raise SystemExit("add-project: cannot unseal")
        if cap("secret", "import", "--manifest", str(manifest), "--from", str(source)).returncode:
            raise SystemExit("add-project: the values were not stored; .env was not changed")
        if services:
            granted = cap("grant", "--secrets-from", str(manifest), "--hours", "0.25", stdout=subprocess.PIPE,
                          text=True)
            if granted.returncode:
                raise SystemExit("add-project: grant failed; .env was not changed")
            emptied = True
            source.write_bytes(blank(original, names))
            run = cap("run", "--task", granted.stdout.strip(), "--manifest", str(manifest), "--", "docker", *compose,
                      "up", "-d", "--force-recreate", "--no-deps", "--wait", *services, cwd=folder)
            if run.returncode == 0:
                time.sleep(5)
                passed = (set(services) <= set(running_services(compose, folder))
                          and container_variables(compose, folder, services) == before)
    finally:
        if emptied and not passed:
            source.write_bytes(original)
            docker(*compose, "up", "-d", "--force-recreate", "--no-deps", *services, cwd=folder)
        stopped = cap("stop").returncode == 0
        if paused and stopped:
            docker("unpause", *paused)
        elif paused:
            say("add-project: WARNING, the instance may be running; the runners stay paused: " + " ".join(paused))
    if not services:
        say(f"stored. .env still holds the values: start the project and run this again. Manifest: {manifest}")
        return 0
    if passed:
        say("done: the services run with values from CAP and .env no longer holds them")
        return 0
    say("add-project: the services did not receive the same variables through CAP; .env was put back")
    return 1


if __name__ == "__main__":
    sys.exit(main())
