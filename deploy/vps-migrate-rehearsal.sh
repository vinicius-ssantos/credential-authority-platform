#!/bin/bash
# Stage A of docs/security/vps-real-secrets.md: deploy/migrate.py with a real CAP and a stand-in kubectl.
# Synthetic values only, loopback only, the instance "rehearsal" alone, everything removed at the end.
# Run it from a checkout; an exported copy of the repository is enough.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd); D=$HOME/cap-migrate-rehearsal; N=rehearsal
[ -e "$D" ] && { echo "ABORT: $D already exists"; exit 1; }
mkdir -p "$D/bin" "$D/cluster" "$D/state"; chmod 700 "$D"
if ! docker info >/dev/null 2>&1; then printf '#!/bin/sh\nexec sudo -n %s "$@"\n' "$(command -v docker)" > "$D/bin/docker"; chmod 700 "$D/bin/docker"; fi
export PATH="$D/bin:$PATH"
if docker ps -a --format '{{.Names}}' | grep -q "^cap-live-$N-" || docker volume ls -q | grep -q "^cap-live-$N-"; then
  echo "ABORT: an instance named $N already exists"; rm -rf "$D"; exit 1; fi
FAILED=0; ok(){ echo "PASS $1"; }; no(){ echo "FAIL $1"; FAILED=1; }
cap(){ "$D/venv/bin/python" -B "$REPO/deploy/cap.py" --name $N "$@"; }
cleanup(){
  cap destroy --yes >/dev/null 2>&1
  [ -z "$(docker ps -a --format '{{.Names}}' | grep "^cap-live-$N-")$(docker volume ls -q | grep "^cap-live-$N-")" ] && ok "instance removed" || no "instance remains"
  rm -rf "$D"; [ $FAILED = 0 ] && echo "RESULT PASS" || { echo "RESULT FAIL"; exit 1; }
}
trap cleanup EXIT
cat > "$D/kubectl.py" <<'PY'
import base64, json, secrets, sys
from pathlib import Path
root, args = Path(__file__).parent / "cluster", sys.argv[1:]
namespace = args[args.index("--namespace") + 1] if "--namespace" in args else None
if "apply" in args:
    body = json.load(sys.stdin)
    (root / f"{body['metadata']['namespace']}.{body['metadata']['name']}.json").write_text(json.dumps(body))
elif "rollout" in args:
    with (root.parent / "rollouts").open("a") as log:
        log.write(" ".join(args[args.index("rollout") + 1:][:2]) + "\n")
elif "secret" in args:
    print((root / f"{namespace}.{args[args.index('secret') + 1]}.json").read_text())
else:
    names = ["app", "files", "binary", "cap-app"]
    print(json.dumps({"items": [{"kind": "Deployment", "metadata": {"namespace": "demo", "name": "svc"},
        "spec": {"template": {"spec": {"containers": [], "volumes": [{"secret": {"secretName": n}} for n in names]}}}}]}))
PY
python3 - "$D/cluster" <<'PY'
import base64, json, secrets, sys
def secret(name, entries):
    data = {k: base64.b64encode(v).decode() for k, v in entries.items()}
    open(f"{sys.argv[1]}/demo.{name}.json", "w").write(json.dumps({"type": "Opaque", "data": data}))
secret("app", {"API_TOKEN": ("synthetic-" + secrets.token_hex(8)).encode(), "PATH": b"synthetic-reserved-name"})
secret("files", {"users.acl": b"user synthetic on >pass\n  two words\n"})
secret("binary", {"blob": b"\xff\x00"})
PY
python3 -m venv "$D/venv" >/dev/null 2>&1 || { no "python venv"; exit 1; }
"$D/venv/bin/python" -m pip install --quiet PyJWT==2.15.0 cryptography==50.0.1 >"$D/pip.log" 2>&1 || { no "pip"; exit 1; }
cap init --share-file "$D/share" >"$D/init.log" 2>&1 || { no "init: $(tail -3 "$D/init.log")"; exit 1; }
cap start --share-file "$D/share" >"$D/start.log" 2>&1 || { no "start"; exit 1; }
cap remote listen --address 127.0.0.1:18444 >/dev/null || { no "listen"; exit 1; }
cap remote export "$D/state/identity.json" >/dev/null || { no "export"; exit 1; }
echo '{"identity":"identity.json","server":"127.0.0.1:18444","actions":{}}' > "$D/state/actions.json"
migrate(){ "$D/venv/bin/python" -B "$REPO/deploy/migrate.py" --state "$D/state" --name $N --kubectl "$D/venv/bin/python $D/kubectl.py" "$@"; }
[ "$(migrate plan | tr '\n' ' ')" = "demo/app demo/binary demo/files " ] && ok "plan lists names" || no "plan"
out=$(migrate run all); code=$?; echo "$out"
[ $code = 1 ] && ok "the binary one is refused and reported" || no "exit $code"
echo "$out" | grep -q "demo/app: migrated, 2 entries, copy identical" && ok "variables migrated" || no "app"
echo "$out" | grep -q "demo/files: migrated, 1 entries, copy identical" && ok "a file entry migrated byte for byte" || no "files"
echo "$out" | grep -q "synthetic" && no "a value was printed" || ok "no value printed"
migrate run demo/app | grep -q "already migrated" && ok "a second run changes nothing" || no "second run"
printf '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"run_action","arguments":{"name":"demo-app"}}}\n' |
  "$D/venv/bin/python" -B "$REPO/deploy/door.py" --config "$D/state/actions.json" --stdio | grep -q '\\"done\\"' && ok "the door runs the new action" || no "door"
new="synthetic-rotated-$RANDOM$RANDOM"
out=$(printf '%s\n' "$new" | migrate rotate demo/app API_TOKEN); echo "$out"
echo "$out" | grep -q "restarted: deployment/svc" && ! echo "$out" | grep -q "$new" && ok "a new value restarts its service, unprinted" || no "rotate"
[ "$(python3 -c 'import base64,json,sys;print(base64.b64decode(json.load(open(sys.argv[1]))["data"]["API_TOKEN"]).decode())' "$D/cluster/demo.cap-app.json")" = "$new" ] && ok "the copy holds the new value" || no "copy"
grep -q "status deployment/svc" "$D/rollouts" && ok "it waits for the service" || no "wait"
old=$(grep -o 'task-[0-9a-f]*' "$D/state/actions.json" | sort | tr '\n' ' ')
out=$(migrate renew); echo "$out"
new_tasks=$(grep -o 'task-[0-9a-f]*' "$D/state/actions.json" | sort | tr '\n' ' ')
echo "$out" | grep -q "demo-app, demo-files" && [ "$old" != "$new_tasks" ] && ok "renewal issues new grants" || no "renew"
printf '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"run_action","arguments":{"name":"demo-app"}}}\n' |
  "$D/venv/bin/python" -B "$REPO/deploy/door.py" --config "$D/state/actions.json" --stdio | grep -q '\\"done\\"' && ok "the action runs with the new grant" || no "renewed door"
cap stop >/dev/null 2>&1
migrate run demo/binary >/dev/null; [ $? = 1 ] && ok "nothing migrates while stopped" || no "stopped"
