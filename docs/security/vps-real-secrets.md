# CAP on the owner's current VPS

**Takes effect only if the owner integrates the pull request that adds this file.** It is a risk acceptance by
the sole operator, not a qualification and not an independent or human review.

**Ends 2027-06-30** (renewed from 2027-01-31; it takes effect when the owner integrates this date), unless the owner
records a new decision. Grants last at most 90 days: `vps-owner.ps1 -Renew`, the owner's alone, issues new ones.

## Stage A: rehearsal with synthetic data (allowed)

An agent may install CAP on the owner's current VPS and run it there:

- one instance named `rehearsal`, with its executor, door and a toy service, all from this repository;
- synthetic values only; the agent may keep that instance's unseal share and identity;
- listening on loopback or the instance's own Docker networks only: no published public port, no firewall change;
- no change to any existing container, network, volume, file or schedule outside its own;
- check first that no other session or deployment is at work there, and that memory and disk suffice;
- destroy it and remove its files at the end, and record what was and was not tested.

## Stage A2: restart of a toy service in k3s (allowed)

An agent may also prove `deploy/k8s_secret.py` on the VPS's k3s, with synthetic values only:

- create one namespace named `cap-rehearsal`, and in it a toy deployment and its Secret; nothing outside it, and no
  cluster-wide object, role or binding;
- the toy runs an image already on the host or a small public one, asks for at most 100 MiB of memory and 0.1 CPU,
  publishes nothing and has no host access;
- use `sudo` only to run `k3s kubectl`, only on that namespace apart from reading whether other pods stay healthy;
- check first that the namespace does not exist and that the host is healthy; delete the namespace at the end, also
  on failure, and record what was and was not tested.

## Stage B: real secrets of one service (allowed)

**The service:** `repo-research-sidecar` (namespace `mcp`). **The secret names, and no others:**
`REPO_RESEARCH_GITHUB_TOKEN` and `REPO_RESEARCH_SIDECAR_API_KEY`.

**The owner alone** runs `init`, `start`, `secret`, `grant`, `revoke`, `backup`, `restore` and `upgrade` on one instance
named `vps`, types the two values, keeps the unseal share and unseals after each restart. A standing delegation,
if any, is bounded per day and ends by 2027-06-30. The API key stays the current one: it is not rotated here.

**An agent may:**

- copy this repository's code to the VPS, and write the actions file, the manifest and scripts the owner runs;
- start the door on loopback, and run or ask only for the declared action: apply the two values to a Secret named
  `cap-repo-research` in `mcp` with `deploy/k8s_secret.py` and restart that one deployment;
- read the sidecar's deployment configuration and pod status and logs, to prepare and check the change;
- prepare, in the repository where the sidecar is declared, the change that points those two variables at
  `cap-repo-research`. The owner integrates and deploys it.

**An agent may not**, outside stage C, open or ask for a value, the share, a backup, the identity or token file, any Kubernetes
Secret's data, or the sidecar's environment, and may not change any other workload.

**Order (stage B):** the action creates `cap-repo-research` first; only then is the sidecar pointed at it. The current
Secret `m8-runtime-research-canary` stays as it is until the owner removes it: pointing the sidecar back to it
restores the service without CAP.

## Stage C: copying the other services' Secrets into CAP (allowed)

Owner decision, 2026-12-30: an agent runs the migration.

**The Secrets:** the Opaque Secrets that a deployment, stateful set, daemon set or cron job of the VPS's k3s names,
outside `kube-system`, `kube-public` and `kube-node-lease`, and not already `cap-*`. New services are covered.

**An agent may** run, on the `vps` instance while the owner has it unlocked:

- `deploy/migrate.py plan` and `deploy/migrate.py run`, from the unmodified code of `main`. It reads those
  Secrets, stores their entries in CAP, grants their delivery, declares one action for each and writes the copy to
  `cap-NAME` in the same namespace. This grant, made by an agent through this tool, is the one exception to
  "no self-grants";
- run those actions again through the door;
- prepare, in the repository where a service is declared, the change that points it at `cap-NAME`. The owner
  integrates and deploys it.

**Changing a migrated value** is the owner's alone: `vps-owner.ps1 -Rotate NAMESPACE/SECRET -Entry NAME` reads
the value the owner copied, stores it in CAP, writes the copy, restarts the services that name the copy and waits
for them. No agent runs it. The original Secret keeps the old value, so pointing a service back after a rotation
restores the old value. What must also change outside the cluster, such as a database password or a token at its
issuer, the owner changes there.

**An agent may not** show, print, copy or keep a value by any other means, run a changed copy of the tool, grant
anything else, change or delete an original Secret, or restart or repoint a workload itself.

**After a run** the owner makes a backup (`vps-owner.ps1 -Backup`). The originals stay until the owner removes
them: pointing a service back restores it without CAP.

## Recovery after a lost share (owner only)

A lost share makes the instance and its backups unreadable. The services keep running from the `cap-*` Secrets.
**The owner alone** runs `vps-owner.ps1 -Reset` and then `vps-owner.ps1 -Recover`, which creates a new instance and
runs `deploy/migrate.py recover`: it reads the `cap-*` Secrets and no original, stores their entries, grants their
delivery, declares their actions and writes nothing to the cluster. No agent runs either. A value stored in CAP and
never applied to its Secret is not recovered. `deploy/migrate.py run` is not used for recovery: for a service not yet
repointed it would overwrite the copy with the original's old value.

## Risks the owner accepts

- The VPS is shared. Anything there with root or Docker access can read every value CAP delivers or holds open.
- In stage C a program the agent starts holds every one of those values in memory, and the agent could have changed
  it. Nothing but this rule prevents that.
- **The agent keeps its administrative access** (owner decision). Agents are kept from the values by this rule,
  not by CAP: the claim is that an agent does not look, not that it cannot.
- A value an agent did read would enter its conversation, outside the owner's machines. Then change that value.
- No independent recovery (#9) and no production qualification (#29).

## Stop at once

Destroy the instance and change the values where they were issued, on any doubt about the VPS, the share, a
backup or an unexplained audit entry.
