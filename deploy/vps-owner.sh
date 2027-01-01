#!/bin/bash
# Owner only (docs/security/vps-real-secrets.md, stage B). Run by deploy/vps-owner.ps1; no agent runs this.
#   setup   create the instance, ask for the two values, declare the one action
#   set     store one of the two values, read from stdin
#   unlock  after a reboot: unseal with the share the .ps1 just placed
#   backup  stop, write backup.tar, start again with the share the .ps1 just placed
#   recover after a lost share and a reset: a new instance that takes its values from the cap-* Secrets
#   upgrade run the code just sent on the existing instance: no value or share is needed
#   reset   destroy the instance and its files
set -u
HERE=$(cd "$(dirname "$0")" && pwd); D=$HOME/cap-vps; N=${CAP_NAME:-vps}
PROJECT=repo-research; KEYS="REPO_RESEARCH_GITHUB_TOKEN REPO_RESEARCH_SIDECAR_API_KEY"
die(){ echo "STOPPED: $1"; exit 1; }
mkdir -p "$D/bin" && chmod 700 "$D" || die "cannot create $D"
if ! docker info >/dev/null 2>&1; then
  printf '#!/bin/sh\nexec sudo -n %s "$@"\n' "$(command -v docker)" > "$D/bin/docker"; chmod 700 "$D/bin/docker"; fi
export PATH="$D/bin:$PATH"
PY=$D/venv/bin/python
cap(){ "$PY" -B "$HERE/cap.py" --name "$N" "$@"; }
MODE=${1:-}
case $MODE in
setup|recover)
  if [ "$MODE" = recover ] && [ -e "$D/instance" ]; then  # Again, for what did not make it the first time.
    "$PY" -B "$HERE/migrate.py" --state "$D" --name "$N" recover; exit 0; fi
  [ -e "$D/instance" ] && die "already set up (use unlock, or reset to start over)"
  [ -x "$PY" ] || python3 -m venv "$D/venv" || die "python venv"
  "$PY" -m pip install --quiet PyJWT==2.15.0 cryptography==50.0.1 || die "pip"
  days=$(( ($(date -d 2027-06-30 +%s) - $(date +%s)) / 86400 )); [ "$days" -ge 1 ] || die "the authorization ended"
  [ "$days" -le 90 ] || days=90  # A standing grant lasts at most 90 days.
  touch "$D/instance"
  echo "Creating the instance (a few minutes)..."
  cap init --share-file "$D/share" >/dev/null || die "init"
  cap start --share-file "$D/share" >/dev/null || die "start"
  cd "$D" || die "cd"
  printf '{"project":"%s","secrets":["%s","%s"]}\n' $PROJECT $KEYS > cap.json
  cap remote listen --address 127.0.0.1:18443 >/dev/null || die "listen"
  cap remote export "$D/identity.json" >/dev/null || die "export"
  task=$(cap grant --secrets-from cap.json --remote --days "$days" --per-day 10) || die "grant"
  args=""; for k in $KEYS; do args="$args,\"--key\",\"$k\""; done
  printf '{"identity":"identity.json","server":"127.0.0.1:18443","actions":{"%s":{"task":"%s","manifest":"cap.json","directory":".","command":["%s","-B","%s","--namespace","mcp","--secret","cap-repo-research","--deployment","repo-research-sidecar","--kubectl","sudo -n k3s kubectl"%s]}}}\n' \
    $PROJECT "$task" "$PY" "$HERE/k8s_secret.py" "$args" > actions.json
  if [ "$MODE" = recover ]; then
    # Exit 0 even when a Secret fails: the share of this instance must still reach the owner.
    if "$PY" -B "$HERE/migrate.py" --state "$D" --name "$N" recover; then echo "DONE: recovered from the cap-* Secrets."
    else echo "WARNING: not everything was recovered (see above). After saving the share, run -Recover again."; fi
    exit 0; fi
  echo "Now the two values. Paste each one and press Enter; nothing is shown."
  for k in $KEYS; do
    until cap secret set $PROJECT "$k" >/dev/null; do echo "Try $k again (Ctrl+C gives up)."; done
  done
  echo "DONE: values stored, grant for $days days, action '$PROJECT' declared. Nothing was applied to the service yet." ;;
set)
  case " $KEYS " in *" ${2:-} "*) ;; *) die "name one of: $KEYS" ;; esac
  cap secret set $PROJECT "$2" >/dev/null || die "not stored: is CAP unlocked?"
  echo "DONE: $2 stored. The service still has the old value until the action runs." ;;
unlock)
  [ -f "$D/share" ] || die "no share was sent"
  cap start --share-file "$D/share" >/dev/null; code=$?; rm -f "$D/share"
  [ $code = 0 ] && echo "DONE: unlocked" || die "did not unlock: is it the current share?" ;;
backup)
  [ -f "$D/share" ] || die "no share was sent"
  trap 'rm -f "$D/share"' EXIT
  rm -f "$D/backup.tar"
  cap backup "$D/backup.tar" >/dev/null; made=$?
  cap start --share-file "$D/share" >/dev/null || die "did not unlock again: run -Unlock with the current share"
  [ $made = 0 ] && echo "DONE: backed up and unlocked" || die "the backup failed; CAP is unlocked again" ;;
upgrade)
  cap upgrade >/dev/null || die "not upgraded. If CAP stopped answering, run -Upgrade again"
  echo "DONE: the broker runs the new code" ;;
reset)
  [ -x "$PY" ] && cap destroy --yes; rm -rf "$D"; echo "DONE: removed" ;;
*) die "setup, recover, set, unlock, backup, upgrade or reset" ;;
esac
