# Design

## Unseal after a reboot
The services that received values keep running: the values are in Kubernetes Secrets. CAP is needed again only
to deliver. So a locked CAP after a reboot is not an outage.

| Option | Owner does | Gives up |
|---|---|---|
| A. Manual (today) | copy the share, run `-Unlock`, when an action is needed | nothing |
| B. Share stored on the VPS, unsealed at boot | nothing | custody: anyone with root there, the agent included, has every value |
| C. Auto-unseal by a key in another service (KMS or a second OpenBao) | nothing | a new service to run or pay and trust; whoever controls the VPS still starts CAP unsealed |
| D. The owner's computer unseals when it sees CAP locked | nothing | the share stored on that computer, where the agent also has a terminal |

Recommendation: A. Reboots are rare and nothing breaks while CAP waits.

## Backup
A backup needs the instance stopped and the share to start it again, so it cannot run unattended without B or D.
The stored state changes only when a value, a grant or a policy changes. Recommendation: back up after each such
change (`-Set` says so), not on a clock. A scheduled reminder that the last file is old can be added if wanted.
This does not meet "backup on a schedule" in #118; the owner decides whether it is enough.

## Storing a value
The value goes from the clipboard to `cap secret set` over SSH standard input: not in arguments, not on disk.
Empty, multi-word and share-shaped clipboards are refused, so a copied command is not stored by mistake.
Values with spaces or several lines still need `secret import`.

## Owner decision, 2026-12-30
Unseal stays manual (option A) and backups follow changes, not a clock.
