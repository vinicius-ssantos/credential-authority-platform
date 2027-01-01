# Evidence: rehearsal on the VPS (stage A of `vps-real-secrets.md`)

2026-12-30, code `65f5d76`, `deploy/vps-rehearsal.sh`, synthetic values only. Run by an agent over SSH from the
owner's computer (authorized by the owner), as `deploy` with `sudo` for Docker commands only.

Before: 4 CPUs, 16 GB of memory with 13.5 GB available, 177 GB free disk, no other login or deployment seen.

Passed: the instance started; the door ran the declared action and the toy service started with the value; after
the value changed, the next run gave the service the new one; no reply carried a value, although the program
printed it; an undeclared action, a request without the token and a revoked task were refused. The instance, its
networks, its ports and its files were removed, and no new non-loopback listener was seen. Memory, idle: about
72 MiB in four containers.

The script's "other containers are the same" check says nothing here: no other Docker container runs on this
host, whose services run in k3s. A separate look at k3s afterwards showed every pod running and ready, with no
restart since the host started, three hours before.

Added to the host and removed by the script: the images it pulled or built. Left behind: Docker's build cache.

Not tested: a real service, a k3s workload receiving values, restart of the VPS and unsealing, backup there, and
load. The `deploy` user has `sudo` without a password, so whoever holds its key administers the host.

## What on the host could reach the values (read-only look, same day)

21 k3s pods: none privileged, none mounting a host path, none using the host's network, process or IPC space.
One adds a capability (CoreDNS, to bind a low port). One service account outside `kube-system` can read
Kubernetes secrets: Traefik, in `edge` only; none there can create or change pods. Service namespaces enforce the
`restricted` or `baseline` pod security level; `default` enforces none. The `docker` and `sudo` groups are empty.

So no running pod was found with a configured way to Docker or the host's files. Not examined: root services and
timers on the host, other sudoers entries, who else holds the deploy key (CI included), whether agent workloads
on this host hold any way in over SSH, and kernel or container escapes. This is one look, not a continuous check.

## Stage A2: restart of a toy service in k3s

2026-12-30, code `06444fc`, `deploy/vps-k3s-toy.sh`, synthetic values only, over the same SSH path. Passed: the toy
started in the new namespace `cap-rehearsal`; `deploy/k8s_secret.py` stored a value and restarted it, and the
running pod had that value; the same again with a second value; the namespace was deleted; every other pod stayed
healthy with no new restart.

Not tested: CAP's instance and this delivery together (each was run separately on the VPS), a real service, and a
service whose deployment is managed from another repository.

## CAP and the k3s delivery together

2026-12-30, code `b7cba14`, `deploy/vps-combined.sh`, synthetic values only. Passed: the door ran the declared
action, which stored the value CAP delivered in a Secret in `cap-rehearsal` and restarted the toy; the running pod
had it, and the new one after a change; no reply carried a value; an undeclared action, a missing token and a
revoked task were refused; the namespace and the instance were removed and the other pods stayed healthy with no
restart. Not tested: unseal after a reboot, restore on the VPS, a real service.

## The sidecar, as read the same day (no values)

One replica, `Recreate` strategy (a restart is a short outage), with readiness and liveness probes. Its two
secret variables come from `m8-runtime-research-canary`. It was last applied with `kubectl` by hand (client-side
apply), so the change that points it at `cap-repo-research` belongs in the manifest it is applied from.

## Stage B: the first real service

2026-12-30, code `7308f2e` on the VPS. The owner ran `deploy/vps-owner.ps1`. The paste of the second value arrived
empty, so the owner set both values by piping them from the Secret `m8-runtime-research-canary` into
`cap secret set` on the VPS. The owner reports saving the unseal share; `~/cap-vps/share` was then absent.

The agent ran the declared action `repo-research` with `deploy/executor.py` (not through the door): status `done`,
`cap-repo-research` existed, the sidecar rolled out. The manifest change was integrated by the owner
(`personal-platform-infra` PR 498) and the owner switched the deployment with `kubectl set env`. The agent then read
both secret variables referring to `cap-repo-research`, the pod ready with no restart and a clean startup log.

NOT_TESTED: a repository search through the gateway with these values (the agent's gateway sign-in was refused);
unseal after a reboot; backup and restore of the instance `vps`; the door as a running service on the VPS.
`m8-runtime-research-canary` is still there as the way back.

Later the same day the owner ran `deploy/vps-search-check.py` (`d2082f7`), piping the API key from
`cap-repo-research` on the VPS, and reported its output: a `repository_overview` of
`vinicius-ssantos/personal-platform-infra` came back and ended in `PASS: the search worked`, so both delivered
values work at the sidecar. The same script with a wrong key, run by the agent, got HTTP 401. It calls the sidecar
directly, so the path through the gateway stays NOT_TESTED.

The same day the owner ran `deploy/vps-owner.ps1 -Backup` (`177dd51`) and reported its output:
`backed up and unlocked`, and the archive saved on their PC after the hash check. So the instance stopped, was
backed up and unsealed again with the share kept by the owner. NOT_TESTED: restore from that archive, unseal
after a reboot of the VPS.

## Restore and a second unseal, rehearsed

2026-12-30, code `dd90dad`, `deploy/vps-restore-rehearsal.sh`, synthetic value, instance `rehearsal`. Passed: a
value delivered, backup, destroy, restore from that backup (6 s), the same value under the same grant, nothing
delivered after `cap stop`, unsealed again and delivering (4 s). The instance and files were removed; the
instance `vps` kept running. NOT_TESTED: a reboot of the host, restore of the `vps` backup itself.

## The door over SSH, with a real MCP client

2026-12-30, code `72d164a` on the VPS. The agent ran the MCP Inspector CLI on the owner's computer against
`door.py --stdio` over SSH: `list_actions` gave `repo-research`; `run_action` returned `done` and the sidecar
restarted and was ready; an undeclared action was refused (`unknown_action`). No reply carried a value. No port
was opened and no token exists. This admits whoever holds that SSH key, who already has root there.
NOT_TESTED: a revoked grant through this path, and use from the owner's own MCP client configuration.

## Unseal after a real reboot (2026-12-30, code at 6d443f9)

The owner asked the agent to reboot the VPS. Before: 21 pods running; k3s, Docker,
Tailscale and the SSH socket enabled at boot. The host came back with boot time
16:51:29 and all 21 pods and the four `cap-live-vps` containers running.

- While sealed, the declared action was refused: `custody_unavailable`.
- The owner ran `vps-owner.ps1 -Unlock` (reported by the owner; the agent did not
  see the share).
- After it, the action returned `done` and the sidecar was running and ready.

NOT_TESTED: restore of a backup of the `vps` instance (the restore rehearsal used
the synthetic instance), and a search through the sidecar after this reboot.

## Migration of the other services' Secrets (2026-12-30, code at 93c9268)

Stage C, after the owner merged it. `migrate.py plan` listed 16 Secrets. `migrate.py run all` reported each as
migrated with an identical copy: 16 Secrets, 32 entries, in `data`, `edge-connector`, `engineering`, `knowledge`
and `mcp`. No value appeared in its output. Originals unchanged; no workload restarted or repointed.

The first attempt stored nothing: docker needs sudo on this host and the caller's `PATH` lacked the stand-in that
`vps-owner.sh` creates. The run that worked added it to `PATH` with the same code; the tool now adds it itself.

NOT_TESTED: any service reading its `cap-*` Secret, and a backup of the instance after the migration.

## Services repointed to CAP-written Secrets (2026-12-30)

The owner integrated `personal-platform-infra` PRs 499 and 500 and applied both on the VPS.

- `m8-metrics-probe` mounts `cap-m8-gateway-canary-secrets`; Prometheus kept receiving the gateway metrics.
- `m8-gateway-canary` reads `cap-m8-gateway-canary-secrets` and `cap-m8-gateway-upstream-auth`. An authenticated
  `github.search_issues` call through the public gateway, run by the owner, returned HTTP 200 with issue data from
  GitHub. The same call also passed authentication before the change. A first attempt returned 502 while the new
  pod was still starting.

`m8-gateway-redis` stays on the original Secret: it has no persistence and a restart would drop OAuth state.

NOT_TESTED: the repo-research upstream through the gateway, and OAuth login. The agent session's own gateway
connector was refused during these checks; the cause is not established.

The same day, after `personal-platform-infra` PR 501, the owner ran the repoint script on the VPS. `github-unified-mcp`,
`platform-named-tunnel`, `ke-context` (database), the `ao-*` workers, `platform-postgres` and `platform-redis` now
reference the `cap-*` Secrets. All pods were ready with no restarts, and their logs showed no authentication failure
in the minutes after the change. The owner's authenticated `github.search_issues` call through the gateway returned
HTTP 200 with GitHub data.

Still on the original Secrets, on purpose: `ke-grants` and `ao-grant` (other scripts rewrite them) and
`m8-gateway-redis`. Provisioning and rotation scripts still write the original names, so a value changed through
them does not reach the CAP copy. The original Secrets were not deleted.

NOT_TESTED: the job each repointed service does beyond starting, except the gateway call above.

## First rotation of a migrated value (2026-12-31 UTC, code at 4e92fca)

The owner ran `vps-owner.ps1 -Rotate mcp/m8-gateway-canary-secrets -Entry GATEWAY_METRICS_TOKEN` with a random
value generated into the clipboard. It reported the value changed and `m8-gateway-canary` and `m8-metrics-probe`
restarted. Both pods were ready with no restarts, Prometheus kept scraping the gateway with the new token, and the
public gateway was ready. The owner then backed up the instance.

The original Secret keeps the old value: pointing the probe or the gateway back at it restores the old token.
NOT_TESTED: rotating a value that must also change outside the cluster.

## Recovery after a lost unseal share (2027-01-01 UTC, code at 83656bf)

A backup stopped CAP and the share offered afterwards was refused, so the instance stayed sealed. The services kept
running from their Secrets. The owner integrated PR 148 and ran, on Windows and the VPS:

- `vps-owner.ps1 -Reset`: instance removed.
- `vps-owner.ps1 -Recover`: new instance; 17 `cap-*` Secrets recovered, 0 failed. The new share was given back from
  the password manager, matched, and only then was its VPS copy deleted.
- `vps-owner.ps1 -Backup`: backed up, unlocked again and the backup copied to the owner's computer.

The original Secrets were not read. The audit history and grants of the old instance are lost, and its backups cannot
be opened. The cause of the refusal is not established.

NOT_TESTED: executing any action on the new instance (a rotation or a renewal).
