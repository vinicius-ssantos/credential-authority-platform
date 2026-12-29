# Recovery times, measured

Part of M15-01 (#29). Synthetic instance, commit `9568c51`, a 4-CPU disposable container, three runs on 2026-12-28.

| Step | Seconds |
|---|---|
| `backup` (includes stopping the instance) | 22.5, 22.5, 22.6 |
| `restore`, up to an unsealed instance that answers | 4.5, 4.7, 5.0 |

## After the servers handle SIGTERM

Code `39cece46c75c2095260372f058668c5f08f38e66`, same kind of container, three runs: `backup` 2.5, 2.5, 2.5 s; `restore` 4.8, 4.9, 4.7 s. The broker and
the emulator ran as process 1 without handling SIGTERM, so each stop waited the full 10 seconds and then killed them.
They now stop accepting, finish requests in flight and exit. An instance created before keeps its old image and the
old time until it is recreated.

This is machine time only: it leaves out noticing the problem, fetching the share, the backup and the image build
on a new machine, and a new App key at the provider. RPO is the time since the last backup, which nothing schedules.
NOT_TESTED on the owner's machine and with the real App.

## Targets

Accepted by the owner on 2026-12-29, for one operator and one instance used on demand.

| Objective | Target | Measured |
|---|---|---|
| Allowed read | 95% within 2 s | p50 0.74 s, p95 0.83 s, max 0.92 s; 100 reads, none failed |
| A revocation takes effect | within 5 s | the command took 1.55 s and the next read was denied (once) |
| RTO: working again after the instance is lost | within 1 hour | machine part only, `restore` about 5 s (above) |
| RPO | no task change lost: `backup` after every grant or revocation | nothing does or reminds this |
| Availability | none | not applicable |

Read and revocation were measured at commit `4518b786375413f7cc02cdfdf22b05e7bc10702a`, synthetic instance with the
emulator, 4-CPU disposable container, one run each. NOT_TESTED: the real provider, the owner's machine, concurrent
reads, a whole recovery timed including the share, the backup and a new App key.

A restore brings back the policy of its backup, so a task revoked afterwards works again until revoked again or
expired. A task lasts at most 24 hours, so a backup older than that restores no live task.
