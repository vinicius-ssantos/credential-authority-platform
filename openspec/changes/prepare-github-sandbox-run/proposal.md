## Why
The owner asked on 2026-12-25 to prepare stage 2: the first contact of the slice with a real provider.

## What Changes
- The lab speaks the GitHub REST shapes and returns only typed result fields.
- An owner-run driver imports an existing App key into disposable custody and runs live checks, with a
  rehearsal against the emulator that CI executes.
- A runbook for the owner's manual steps.

Scope: preparation and rehearsal. Non-goals: creating the App, handling a real key in any agent session
or CI, real use, persistence of custody.
Trust domains: owner machine, disposable lab, GitHub.

## Capabilities
### New Capabilities
- `cap-github-sandbox-run`: the owner-run sandbox execution and its limits.
### Modified Capabilities
None.

## Impact
`lab/`, one CI step. Admission rules are unchanged.
