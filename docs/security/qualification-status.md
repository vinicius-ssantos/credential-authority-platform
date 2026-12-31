# Qualification status, 2026-12-31

Part of M15-01 (#29). **CAP is not qualified.** Measured by an agent at `main` 70c6a315f77ace91c13f368d6a91158ba4433e40, with synthetic data in a
disposable 4-CPU container. Image builds here added this container's proxy certificate in a throwaway copy or
wrapper; the committed files have none.

## Measured

| What | Result |
|---|---|
| Unit tests | 157 passed |
| `deploy/selftest.py` (instance life, including backup, loss and restore) | 62 of 62, three runs |
| `tools/sbom.py` | 142 components; one package with listed ids: busybox 1.38.0-r9 in the OpenBao image, 4 ids |
| Newest OpenBao image on ghcr.io | the pinned digest (2.7.4): no published image has the busybox fix |
| `backup` | 3.4, 3.1, 3.1 s |
| `restore` to an unsealed instance that answers | 5.6, 5.4, 5.4 s |

Read and revocation times and the accepted targets are in [recovery-times.md](recovery-times.md); they were not
measured again. The other lab programs run in CI on each commit.

## Against the acceptance criteria of #29

| Criterion | State |
|---|---|
| No open critical findings | None with a critical score in the inventory. Software built into the images is not inventoried and reachability was not assessed |
| Measured SLO and RTO | Partly: machine time only, synthetic instance |
| Measured RPO | Not met: it is the time since the last backup, and nothing schedules one |
| Runbooks | The owner commands in `deploy/README.md`; a whole recovery on a new machine was never timed |
| Signed evidence | Not met: nothing signs it. It needs a key only the owner holds, or an owner decision to let CI sign |
| Automated adversarial review | Door, executor and migration tool (commit ed9bbf5); broker, policy and custody (commit 6220e8f). The two high findings of the second are fixed in code; four lower ones are open (below). Independent review is not required (`cap-independent-admission`) and none happened |
| Dependency #25 (M11-02) and the other listed ones | #25 is open |

## Residual risks of the real use

- An agent that can act as the owner's Windows account reads `.env` files and backups (Desktop Commander).
- The provider's connector can add a `root` key or change the firewall (Hostinger).
- The administrator SSH key now needs a passphrase, and the agent's key only reaches the door. Neither is checked
  by any test.
- Values in `.env` files on the PC remain, by the owner's choice.
- A Cloudflare token of an unknown login stays active; the owner accepted that on 2026-12-31.

## Open findings of the automated review of 6220e8f

- Reduced, not closed: at most 30 refusals a minute per certificate are recorded, but the log is still read whole on
  each request and never rotated.
- `cap.py remote disable` refuses a leaked remote identity; it is not replaced without recreating the instance.
- A revocation is read again just before acting; one that arrives during the action itself does not undo it.
- A relay connection ends after 120 seconds; 32 new ones can still occupy it for that long.

On the VPS the broker listens on loopback only. The administration log has no checkpoint. A writer of the delivery
log who also writes the control volume, or who rewrites only what follows the last checkpoint and also writes the
state volume, is still not detected.
