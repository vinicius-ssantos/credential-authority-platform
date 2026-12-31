## Context
A grant lasts at most 90 days and never past the authorization.

## Decisions
`migrate.py renew` is the owner's alone: it issues new grants, and no agent runs it. The new date is the owner's
decision, taken by integrating the change. Stage C does not change what an agent may run.
