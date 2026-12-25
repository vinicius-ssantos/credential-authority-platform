## Why
M10-01 (#22). The M0 inventory counts a fixed list of markers in tracked files at HEAD. It neither scans history for leaked values nor tells the operator which environment variables a project needs.

## What Changes
Add a local discovery tool that runs a pinned secret scanner over the history of explicitly named repositories and lists the environment variable names that tracked files at HEAD reference, with declared coverage limits.

## Capabilities
### New Capabilities
- `cap-redacted-discovery`: value-free leak and variable-name discovery over authorized repositories.
### Modified Capabilities
None. `credential-inventory` is unchanged.

## Impact
New `tools/discover.py`, tests and one CI step. Verified with synthetic repositories only. Running it on the owner's real repositories needs their separate authorization. No credential is read for use, issued or stored.
