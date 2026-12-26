## Context
An App installation has permissions and a repository selection. `GET /app/installations/{id}` (App JWT) returns the permissions and whether the selection is `all` or `selected`, not the selected list.

## Goals / Non-Goals
Report differences. No remediation, no recommendation of new policy (#26), no continuous monitoring.

## Decisions
- Needed rights are the union of the operations of tasks that are neither revoked nor expired. Permissions no catalog operation can use are listed separately.
- The comparison reads three files and has no network access, so it cannot change a grant.
- The repository list is taken from the snapshot when the operator supplies it. CAP does not issue an installation-wide token to discover it.
- A check that could not be made yields `incomplete`, never `in_sync`.
- The audit chain is verified before usage is read.

## Risks / Trade-offs
The policy file is read as given; its authenticity is checked by the broker, not by this tool. The snapshot is only as current as its collection. GitHub does not report which permissions a token exercised.

## Migration Plan
None. Additive.

## Open Questions
Who collects the repository list on a schedule.
