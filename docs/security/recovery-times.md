# Recovery times, measured

Part of M15-01 (#29). Synthetic instance, commit `9568c51`, a 4-CPU disposable container, three runs on 2026-12-28.

| Step | Seconds |
|---|---|
| `backup` (includes stopping the instance) | 22.5, 22.5, 22.6 |
| `restore`, up to an unsealed instance that answers | 4.5, 4.7, 5.0 |

This is machine time only: it leaves out noticing the problem, fetching the share, the backup and the image build
on a new machine, and a new App key at the provider. RPO is the time since the last backup, which nothing schedules.
No SLO, RTO or RPO target has been set by the owner. NOT_TESTED on the owner's machine and with the real App.
