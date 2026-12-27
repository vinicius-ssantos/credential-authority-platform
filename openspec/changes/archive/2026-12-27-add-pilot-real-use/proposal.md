## Why
The owner authorized a bounded read-only pilot (docs/security/pilot-real-use.md, PR #71). The tool cannot run it.

## What Changes
`deploy/cap.py init --github-app` imports the owner's App key, verifies the installation at the provider against the pilot's limits and stops after its end date. A rehearsal runs the same path on the emulator.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-persistent-instance`: a real provider within the pilot's limits.

## Impact
`deploy/`, the persistent enrollment and the emulator. The broker is unchanged.
