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
load. **Not checked, and required before stage B:** which workloads on the host can reach Docker or the host's
files. The `deploy` user has `sudo` without a password, so whoever holds its key administers the host.
