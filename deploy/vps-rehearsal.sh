#!/bin/bash
# Stage A of docs/security/vps-real-secrets.md: synthetic values only, loopback only, removed at the end.
set -u
# The source is a `git archive` the owner's computer sent: the host needs no GitHub credential.
SRC=$HOME/cap-src; COMMIT=${1:?usage: vps-rehearsal.sh COMMIT}
D=$HOME/cap-rehearsal; N=rehearsal
command -v ss >/dev/null || { echo "ABORT: ss is needed to check ports"; exit 1; }
if [ -e "$D" ]; then echo "ABORT: $D already exists"; exit 1; fi
mkdir -p "$D/bin" "$D/svc"; chmod 700 "$D"; cd "$D"
REAL=$(command -v docker)
if ! docker info >/dev/null 2>&1; then printf '#!/bin/sh\nexec sudo -n %s "$@"\n' "$REAL" > bin/docker; chmod 700 bin/docker; fi
export PATH="$D/bin:$PATH"
if docker ps -a --format '{{.Names}}' | grep -q "^cap-live-$N-" || docker volume ls -q | grep -q "^cap-live-$N-"; then
  echo "ABORT: an instance named $N already exists"; cd; rm -rf "$D"; exit 1; fi
for p in 18443 18600 18700; do ss -ltn | grep -q ":$p " && { echo "ABORT: port $p is in use"; cd; rm -rf "$D"; exit 1; }; done
others(){ docker ps --format '{{.ID}} {{.Names}}' | grep -v " cap-live-$N-" | sort; }
others > before.containers; docker images -q | sort -u > before.images; docker network ls --format '{{.Name}}' | sort > before.networks
ss -ltnH | awk '{print $4}' | sort -u > before.ports
ok(){ echo "PASS $1"; }; no(){ echo "FAIL $1"; FAILED=1; }; FAILED=0
cap(){ python3 -B "$D/repo/deploy/cap.py" --name $N "$@"; }
cleanup(){
  cd "$D" 2>/dev/null || return
  [ -f door.pid ] && kill "$(cat door.pid)" 2>/dev/null
  [ -f svc/pid ] && kill "$(cat svc/pid)" 2>/dev/null
  [ -d repo ] && cap destroy --yes >/dev/null 2>&1
  docker images -q | sort -u | comm -13 before.images - | xargs -r docker rmi >/dev/null 2>&1
  others | diff -q before.containers - >/dev/null && ok "other containers are the same" || { no "other containers changed"; others | diff before.containers -; }
  docker network ls --format '{{.Name}}' | sort | diff -q before.networks - >/dev/null && ok "no network left behind" || no "networks differ"
  [ -z "$(docker ps -a --format '{{.Names}}' | grep "^cap-live-$N-")$(docker volume ls -q | grep "^cap-live-$N-")" ] && ok "instance removed" || no "instance remains"
  ss -ltnH | awk '{print $4}' | sort -u | grep -E ':(18443|18600|18700)$' >/dev/null && no "a port is still open" || ok "ports closed"
  cd; rm -rf "$D"; [ -e "$D" ] && no "files remain" || ok "files removed"
  [ $FAILED = 0 ] && echo "RESULT PASS" || echo "RESULT FAIL"
}
trap cleanup EXIT
mv "$SRC" repo || { no "no source in $SRC"; exit 1; }
echo "commit $COMMIT"
python3 -m venv venv >venv.log 2>&1 || { no "python venv: $(tail -1 venv.log)"; exit 1; }
. venv/bin/activate
pip install --quiet PyJWT==2.15.0 cryptography==50.0.1 >pip.log 2>&1 || { no "pip: $(tail -1 pip.log)"; exit 1; }
cap init --share-file "$D/share" >init.log 2>&1 || { no "init: $(tail -3 init.log)"; exit 1; }
cap start --share-file "$D/share" >start.log 2>&1 || { no "start: $(tail -3 start.log)"; exit 1; }
ok "instance started"
new(){ python3 -c "import secrets;print('synthetic-'+secrets.token_hex(8))"; }
new | cap secret set demo API_KEY >/dev/null 2>set.log || { no "secret set"; exit 1; }
echo '{"project":"demo","secrets":["API_KEY"]}' > cap.json
cap remote listen --address 127.0.0.1:18443 >listen.log 2>&1 && cap remote export "$D/identity.json" >>listen.log 2>&1 || { no "remote: $(tail -2 listen.log)"; exit 1; }
task=$(cap grant --secrets-from cap.json --remote --days 1 --per-day 10 2>grant.log)
cat > svc/service.py <<'PY'
import hashlib, os
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(hashlib.sha256(os.environ["API_KEY"].encode()).hexdigest()[:8].encode())
HTTPServer(("127.0.0.1", 18700), H).serve_forever()
PY
cat > svc/restart.py <<'PY'
import os, signal, subprocess, sys, time, urllib.request
try: os.kill(int(open("pid").read()), signal.SIGTERM); time.sleep(0.5)
except (OSError, ValueError): pass
p = subprocess.Popen([sys.executable, "service.py"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open("pid", "w").write(str(p.pid))
print(os.environ["API_KEY"])  # Must never come back to the caller.
for _ in range(50):
    try: urllib.request.urlopen("http://127.0.0.1:18700", timeout=1); sys.exit(0)
    except OSError: time.sleep(0.1)
sys.exit(1)
PY
printf '{"identity":"identity.json","server":"127.0.0.1:18443","actions":{"restart-toy":{"task":"%s","manifest":"cap.json","directory":"svc","command":["python3","restart.py"]}}}' "$task" > actions.json
python3 -c "import secrets;print(secrets.token_hex(24))" > token
nohup python3 -B repo/deploy/door.py --config actions.json --token-file token --listen 127.0.0.1:18600 >door.log 2>&1 &
echo $! > door.pid; sleep 2
ask(){ curl -s --noproxy '*' -m 60 -H "Authorization: Bearer $(cat token)" -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":$1}" http://127.0.0.1:18600/mcp; }
run='{"name":"run_action","arguments":{"name":"restart-toy"}}'
svc(){ curl -s --noproxy '*' -m 5 http://127.0.0.1:18700; }
a=$(ask "$run"); first=$(svc)
case $a in *'\"done\"'*) ok "action restarts the toy service" ;; *) no "action: $a" ;; esac
new | cap secret set demo API_KEY >/dev/null 2>set.log
b=$(ask "$run"); second=$(svc)
[ -n "$first" ] && [ -n "$second" ] && [ "$first" != "$second" ] && ok "a changed value reaches the service" || no "value change"
case $a$b in *synthetic-*) no "a value came back to the caller" ;; *) ok "no value in replies" ;; esac
case $(ask '{"name":"run_action","arguments":{"name":"other"}}') in *unknown_action*) ok "undeclared action refused" ;; *) no "undeclared action" ;; esac
[ "$(curl -s -o /dev/null -w '%{http_code}' --noproxy '*' -d '{}' http://127.0.0.1:18600/mcp)" = 401 ] && ok "no token refused" || no "token check"
cap revoke "$task" >/dev/null 2>&1
case $(ask "$run") in *task_revoked*) ok "revoked task refused" ;; *) no "revocation" ;; esac
ss -ltnH | awk '{print $4}' | sort -u | comm -13 before.ports - | grep -vE '^(127\.|\[::1\])' | sed 's/^/new non-loopback listener: /'
docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' | grep "cap-live-$N-"
