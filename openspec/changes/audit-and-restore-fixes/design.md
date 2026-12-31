## Context
`lab/cap/` and `deploy/` run with real values, so the owner integrates this change.

## Decisions
The checkpoint stays in the control volume, which the broker mounts read-only. A restore cannot learn what was
revoked later, so it revokes all; secrets deleted later still come back, and the tool says so.

An existing instance keeps its old broker image until it is recreated.
