## Context
Identity registry changes already use a committed, versioned, administrator-only path.

## Goals / Non-Goals
Reuse that path for tasks. Non-goals: a policy language, roles, approvals, delegation between agents.

## Decisions
Grant and revoke are the only actions. A grant names an enrolled identity with matching project and
environment, expires within 24 hours and uses a new id. The catalog stays in code.

## Threat model and trust boundaries
A workload cannot sign administrator changes. A writer of the policy file cannot grant without also
writing the administrator audit, which the broker mounts read-only. An administrator or host owner can
rewrite both: not detected.

## Risks / Trade-offs
A revocation applies from the next admission; an operation already admitted finishes.

## Migration Plan and rollback
Lab volumes are recreated on every run; revert the commit to roll back.

## Open Questions
None.
