## Why
During the pilot, `grant` after a refused `init` printed a Docker traceback, and a placeholder task name was typed
into `read`.

## What Changes
- A command on a missing instance names it and says what to run.
- `grant` prints the matching `read` command on standard error.
- The refusal of an App on all repositories says how to fix it.

## Capabilities
### Modified Capabilities
- `cap-persistent-instance`: missing instance.
