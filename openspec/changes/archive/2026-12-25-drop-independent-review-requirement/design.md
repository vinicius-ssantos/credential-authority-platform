## Context
`cap-independent-admission` kept an M15 independent security review that the owner or an agent could
not satisfy.

## Goals / Non-Goals
Goal: a production gate one operator can meet, stated honestly. Non-goal: relaxing technical controls.

## Decisions
Replace the reviewer with two explicit items: a dedicated automated security review and a written
owner acceptance. Keep the prohibition on describing either as independent.

## Threat model and trust boundaries
Lost control: a second person who could catch a design error, a malicious or mistaken change, or a
compromised owner account before real credentials depend on CAP. Automated reviewers share blind spots
with the agents that write the code. The remaining controls do not replace that person.

## Risks / Trade-offs
Higher chance that a flaw reaches real use. Accepted by the owner by integrating this change.

## Migration Plan and rollback
Wording only; revert the merge to restore the requirement.

## Open Questions
None.
