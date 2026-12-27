## Context
Authorization is recorded in AGENTS.md and the pilot document.

## Goals / Non-Goals
Enforce in code what code can see. Not: proving who runs the command or which machine it is.

## Decisions
- The key goes by standard input into custody, non-exportable.
- After enrollment the provider is asked for permissions, selection and installed repositories; any excess destroys the instance.
- The end date stops init, start, grant and restore, and caps task expiry.

## Risks / Trade-offs
The App can be widened at GitHub after enrollment; the broker still requests only read permissions per token. A running instance keeps serving unexpired tasks, which end no later than the pilot.

## Migration Plan
`destroy` and delete the App.

## Open Questions
None.
