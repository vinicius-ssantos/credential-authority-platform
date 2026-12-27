## Why
M8-01 (#19). A green run does not prove that the exact commit entering a branch was the one checked.

## What Changes
`tools/gate.py`: an automated qualifier signs evidence for one repository, ref, base and head; a git `update` hook admits only that.

## Capabilities
### New Capabilities
- `cap-merge-gate`: commit-bound admission in a repository that runs the hook.
### Modified Capabilities
None.

## Impact
Lab tooling only. No change to this repository's admission rules or to any GitHub repository. The issue asks for independent qualification; this is automation under the sole operator and does not satisfy that.
