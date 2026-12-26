## Context
Tasks last at most a day and ids are never reused.

## Goals / Non-Goals
Suggest removals and lower budgets. Never apply them, never suggest more.

## Decisions
- Evidence is gathered per principal, project and environment across tasks.
- A suggestion needs at least 3 granting tasks over 30 days; one use keeps the permission.
- Policy history comes from the administrator audit, so a recent permission is not judged by older history.

## Risks / Trade-offs
Rare work outside the history looks unused. A truncated audit hides use. Misuse looks like use.

## Migration Plan
None.

## Open Questions
Retention of audit history long enough to cover yearly work.
