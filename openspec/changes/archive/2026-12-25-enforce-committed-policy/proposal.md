## Why
The broker trusted whatever policy file it read at startup: no record of who granted a task, no
revocation without restart and no defence against an edited or older file (M3-01 #10, M3-02 #11).

## What Changes
Policy changes only through the registrar with the administrator key, committed to the administrator
audit. The broker reads it on every request. A provider capability catalog documents the operations.
Trust domains: administrator, workload, broker.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-synthetic-slice`: adds administered policy.

## Impact
Synthetic lab only. No real provider, credential or production change.
