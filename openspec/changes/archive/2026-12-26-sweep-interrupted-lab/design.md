## Context
The runner signals the step's shell, so the lab process did not receive the cancel and its own cleanup did not run. The Docker daemon is shared with the owner's other work.

## Goals / Non-Goals
Remove what an interrupted job created, and nothing else. No general pruning of the daemon.

## Decisions
- `CAP_LAB_SCOPE` (run id and attempt in CI) prefixes lab and discovery resource names. `lab/sweep.py` refuses to run without it and matches names by that prefix only.
- Lab steps use `exec` so the signal reaches Python.
- The sweep step uses `always()` and fails if something remains.

## Risks / Trade-offs
A runner host that dies cannot run the step; leftovers then need manual removal. Runs outside CI without a scope are not swept.

## Migration Plan
None.

## Open Questions
None.
