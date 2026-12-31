# Owner's real secrets for the owner's own projects, on the owner's computer

**Takes effect only if the owner integrates the pull request that adds this file.** It is a risk acceptance by
the sole operator, not a qualification and not an independent or human review.

**Ends 2027-06-30** (owner decision: it takes effect when the owner integrates this date). After that date the instance is destroyed with its backups, unless the owner records a new
decision. The values the project needs stay where the owner keeps them outside CAP.

## Allowed

- One instance (`deploy/`, named `infra`) on the owner's own computer, separate from the pilot.
- The secrets of projects the owner owns and keeps on that computer, each listed by name in its own manifest. The
  manifests stay outside this repository.
- The owner alone runs `init`, `start`, `secret`, `grant`, `run`, `backup` and `restore`, and keeps the unseal
  share. Programs that receive the values are started by the owner, on that computer.
- No agent runs those commands, or reads, receives or asks for a value, the share, a backup or the `.env` file's
  contents. An agent may help with names, counts, documentation and code.

## Not allowed

The remote client (`remote listen`, `remote export`), the VPS or any shared host, a project of someone else, or CAP
managing or rotating anything at a provider. Changing what runs in production needs its own authorization.

## How it is used

Start and unseal, grant for the shortest useful time, run, then `stop`. The self-hosted CI runner on that computer
is paused or stopped while the instance is running: it can reach Docker.

## Stop at once

Destroy the instance, delete its backups and change the values where they were issued, on any doubt about the
computer, the share, a backup or an unexplained audit entry.

## Risks accepted

- No independent recovery (#9) and no production qualification (#29); the stage 3 requirement of independent
  release and recovery is waived for this use only.
- **Agents are kept out by this rule, not by CAP.** Docker access or the owner's account equals administrator. An
  agent with a shell on that computer could read the values from a running container, or grant itself a task.
- A delivered value leaves CAP: the program, and anyone with Docker access to a container it starts, can read and
  keep it. Revoking does not take it back.
- One instance and one unseal share hold the secrets of every listed project: losing or exposing them reaches all.
- The `.env` file and its old copies still hold the values until the owner removes them. CAP does not yet replace
  them as the only copy.
- Real use of secret storage is new: it has been tested with synthetic values only. Losing the share, or the
  computer without a backup, loses what was stored.
