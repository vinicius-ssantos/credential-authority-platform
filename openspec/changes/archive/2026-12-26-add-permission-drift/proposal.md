## Why
M10-02 (#23). Nothing compares what the provider has granted to CAP's App with what the approved policy needs, or with what was actually used.

## What Changes
Add a read-only comparison of approved policy, observed installation grants and audited usage, and collect the installation's grants in the sandbox run.

## Capabilities
### New Capabilities
- `cap-permission-drift`: detect excess and missing rights without changing any.
### Modified Capabilities
None.

## Impact
New `tools/drift.py`, one provider read, an emulator endpoint and sandbox checks. No grant is changed. Live collection needs the App key and is run only at the owner's request.
