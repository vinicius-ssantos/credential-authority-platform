## Why
A cancelled CI `lab` job left containers and networks on the self-hosted runner. They exhausted Docker's address pools and failed the following jobs.

## What Changes
Scope each job's disposable resources by name and remove that scope in a step that also runs on cancellation.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-synthetic-slice`: cleanup of an interrupted run.

## Impact
Lab tooling and the validation workflow. No check is removed or weakened.
