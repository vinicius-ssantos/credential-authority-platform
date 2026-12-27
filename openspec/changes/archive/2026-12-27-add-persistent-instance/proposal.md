## Why
The broker and key store run only as a disposable lab, so nothing can be used day to day.

## What Changes
`deploy/cap.py` runs a persistent instance on one machine: enroll once, unseal after restarts, grant, read, back up and restore. It starts with no tasks.

## Capabilities
### New Capabilities
- `cap-persistent-instance`: a single-machine instance that fails closed and can be restored.
### Modified Capabilities
None.

## Impact
New `deploy/`; the broker optionally renews its signing token; certificate lifetime is a parameter. No policy limit changes. Authorizes no real credential.
