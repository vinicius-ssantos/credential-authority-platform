## Why
Issue #24: database grants were qualified on their own; CAP identity, task policy and audit did not cover them.

## What Changes
- Typed database reads in the broker: a named query on a database the task names.
- Custody issues a short login that the broker uses and revokes; the caller receives rows only.

## Capabilities
### Modified Capabilities
- `cap-postgres-grants`: grants are used only through the broker.
