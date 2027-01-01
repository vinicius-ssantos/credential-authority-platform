## Decisions

- Source is the `cap-*` Secrets, listed by name first; no original is read, and nothing is written to the cluster.
- `repo-research` keeps the action `vps-owner.sh` declares; only its values are imported.
- A failed Secret does not stop the run, so the new share still reaches the owner; `-Recover` again retries.

## Limits

A value stored in CAP and never applied is lost. Audit history and grants of the old instance are lost.
