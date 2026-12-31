#!/bin/bash
# Stage A of docs/security/vps-real-secrets.md: back up, destroy, restore and unseal a second time.
# Synthetic values only, no published port, the instance "rehearsal" alone, everything removed at the end.
set -u
SRC=$HOME/cap-src; COMMIT=${1:?usage: vps-restore-rehearsal.sh COMMIT}
D=$HOME/cap-restore-rehearsal; N=rehearsal
[ -e "$D" ] && { echo "ABORT: $D already exists"; exit 1; }
mkdir -p "$D/bin"; chmod 700 "$D"; cd "$D"
if ! docker info >/dev/null 2>&1; then printf '#!/bin/sh\nexec sudo -n %s "$@"\n' "$(command -v docker)" > bin/docker; chmod 700 bin/docker; fi
export PATH="$D/bin:$PATH"
if docker ps -a --format '{{.Names}}' | grep -q "^cap-live-$N-" || docker volume ls -q | grep -q "^cap-live-$N-"; then
  echo "ABORT: an instance named $N already exists"; cd; rm -rf "$D"; exit 1; fi
others(){ docker ps --format '{{.ID}} {{.Names}}' | grep -v " cap-live-$N-" | sort; }
others > before.containers; docker images -q | sort -u > before.images; docker network ls --format '{{.Name}}' | sort > before.networks
ok(){ echo "PASS $1"; }; no(){ echo "FAIL $1"; FAILED=1; }; FAILED=0
cap(){ python3 -B "$D/repo/deploy/cap.py" --name $N "$@"; }
cleanup(){
  cd "$D" 2>/dev/null || return
  [ -d repo ] && cap destroy --yes >/dev/null 2>&1
  docker images -q | sort -u | comm -13 before.images - | xargs -r docker rmi >/dev/null 2>&1
  others | diff -q before.containers - >/dev/null && ok "other containers are the same" || { no "other containers changed"; others | diff before.containers -; }
  docker network ls --format '{{.Name}}' | sort | diff -q before.networks - >/dev/null && ok "no network left behind" || no "networks differ"
  [ -z "$(docker ps -a --format '{{.Names}}' | grep "^cap-live-$N-")$(docker volume ls -q | grep "^cap-live-$N-")" ] && ok "instance removed" || no "instance remains"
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
python3 -c "import secrets;print('synthetic-'+secrets.token_hex(8))" > value
cap secret set demo API_KEY < value >/dev/null 2>set.log || { no "secret set"; exit 1; }
want=$(tr -d '\n' < value | sha256sum | cut -c1-12)
echo '{"project":"demo","secrets":["API_KEY"]}' > cap.json
task=$(cap grant --secrets-from cap.json --days 1 --per-day 10 2>grant.log) || { no "grant: $(tail -2 grant.log)"; exit 1; }
got(){ cap run --task "$task" --manifest cap.json -- sh -c 'printf %s "$API_KEY" | sha256sum | cut -c1-12' 2>run.log | tail -1; }
[ "$(got)" = "$want" ] && ok "value delivered before the backup" || { no "delivery: $(tail -2 run.log)"; exit 1; }
cap backup "$D/backup.tar" >backup.log 2>&1 || { no "backup: $(tail -2 backup.log)"; exit 1; }
ok "backup written ($(du -h backup.tar | cut -f1))"
cap destroy --yes >/dev/null 2>&1; docker volume ls -q | grep -q "^cap-live-$N-" && { no "destroy"; exit 1; }
ok "instance destroyed"
SECONDS=0
cap restore "$D/backup.tar" --share-file "$D/share" --keep-grants >restore.log 2>&1 || { no "restore: $(tail -3 restore.log)"; exit 1; }
ok "restored from the backup in ${SECONDS}s"
[ "$(got)" = "$want" ] && ok "same value and grant after restore" || { no "delivery after restore: $(tail -2 run.log)"; exit 1; }
cap stop >/dev/null 2>&1; [ "$(got)" = "$want" ] && no "delivered while stopped" || ok "nothing delivered while stopped"
SECONDS=0
cap start --share-file "$D/share" >start.log 2>&1 || { no "unseal again: $(tail -3 start.log)"; exit 1; }
[ "$(got)" = "$want" ] && ok "unsealed again and delivering in ${SECONDS}s" || no "delivery after unseal: $(tail -2 run.log)"
