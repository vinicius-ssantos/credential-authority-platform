#!/bin/bash
# Stage A2 of docs/security/vps-real-secrets.md: a toy service in its own namespace, synthetic values, removed.
set -u
NS=cap-rehearsal; HERE=$(cd "$(dirname "$0")" && pwd); KUBECTL="sudo -n k3s kubectl"
k(){ $KUBECTL "$@"; }
unhealthy(){ k get pods -A --no-headers | awk -v ns=$NS '$1!=ns && $4!="Completed" { split($3,r,"/"); if ($4!="Running" || r[1]!=r[2]) n++ } END { print n+0 }'; }
restarts(){ k get pods -A --no-headers | awk -v ns=$NS '$1!=ns { s+=$5 } END { print s+0 }'; }
ok(){ echo "PASS $1"; }; no(){ echo "FAIL $1"; FAILED=1; }; FAILED=0
k get namespace $NS >/dev/null 2>&1 && { echo "ABORT: namespace $NS already exists"; exit 1; }
[ "$(unhealthy)" = 0 ] || { echo "ABORT: some pod is not healthy"; exit 1; }
BEFORE=$(restarts)
cleanup(){
  k delete namespace $NS --wait=true --timeout=120s >/dev/null 2>&1
  k get namespace $NS >/dev/null 2>&1 && no "namespace remains" || ok "namespace deleted"
  [ "$(unhealthy)" = 0 ] && ok "other pods healthy" || no "a pod is unhealthy"
  [ "$(restarts)" = "$BEFORE" ] && ok "no other pod restarted" || no "restart count changed"
  [ $FAILED = 0 ] && echo "RESULT PASS" || echo "RESULT FAIL"
}
trap cleanup EXIT
k create namespace $NS >/dev/null || { no "create namespace"; exit 1; }
k apply -f - >/dev/null <<'YAML' || { no "create toy"; exit 1; }
apiVersion: apps/v1
kind: Deployment
metadata: {name: toy, namespace: cap-rehearsal}
spec:
  replicas: 1
  selector: {matchLabels: {app: toy}}
  template:
    metadata: {labels: {app: toy}}
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 1
      securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: RuntimeDefault}}
      containers:
        - name: c
          image: python:3.13-alpine
          command: ["sleep", "3600"]
          env: [{name: API_KEY, valueFrom: {secretKeyRef: {name: cap-toy, key: API_KEY, optional: true}}}]
          resources:
            requests: {cpu: 10m, memory: 16Mi}
            limits: {cpu: 100m, memory: 100Mi}
          securityContext: {allowPrivilegeEscalation: false, capabilities: {drop: [ALL]}, readOnlyRootFilesystem: true}
YAML
k -n $NS rollout status deployment toy --timeout=180s >/dev/null && ok "toy started" || { no "toy did not start"; exit 1; }
hash8(){ tr -d '\n' | sha256sum | cut -c1-8; }
for n in first second; do
  v=synthetic-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')
  API_KEY=$v python3 -B "$HERE/k8s_secret.py" --namespace $NS --secret cap-toy --deployment toy --key API_KEY --kubectl "$KUBECTL" \
    && ok "$n delivery restarts the toy" || { no "$n delivery"; exit 1; }
  got=""
  for i in 1 2 3 4 5 6; do got=$(k -n $NS exec deploy/toy -- printenv API_KEY 2>/dev/null | hash8); [ "$got" = "$(echo "$v" | hash8)" ] && break; sleep 3; done
  [ "$got" = "$(echo "$v" | hash8)" ] && ok "$n value is in the running pod" || no "$n value not seen"
done
