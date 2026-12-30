# CAP on the owner's current VPS

**Takes effect only if the owner integrates the pull request that adds this file.** It is a risk acceptance by
the sole operator, not a qualification and not an independent or human review.

**Ends 2027-01-31**, unless the owner records a new decision.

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

## Stage B: real secrets (not allowed yet)

No real secret goes to the VPS under this document. A later change, integrated by the owner, names the first
service and its secret names. The conditions it starts from:

- the owner alone runs `init`, `start`, `secret`, `grant`, `backup` and `restore`, types the values, keeps the
  unseal share and unseals after each restart;
- an agent asks only for actions the owner declared, and neither opens nor asks for a value, the share, a
  backup, an identity file or a service's environment;
- stage A has passed, including which containers on that host can reach Docker or the host's files;
- the service is one of low criticality, and there is a way to bring it back without CAP.

## Risks the owner accepts

- The VPS is shared. Anything there with root or Docker access can read every value CAP delivers or holds open.
- **The agent keeps its administrative access** (owner decision). Agents are kept from the values by this rule,
  not by CAP: the claim is that an agent does not look, not that it cannot.
- A value an agent did read would enter its conversation, outside the owner's machines. Then change that value.
- No independent recovery (#9) and no production qualification (#29).

## Stop at once

Destroy the instance and change the values where they were issued, on any doubt about the VPS, the share, a
backup or an unexplained audit entry.
