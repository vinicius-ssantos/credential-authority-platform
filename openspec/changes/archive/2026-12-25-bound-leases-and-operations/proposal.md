## Why
M5 and M6 (#14 to #17): leases had states but no enforced transitions or expiry bound, so an unconfirmed
token stayed open for ever with nothing to say about it; there was no rate limit.

## What Changes
Enforced lease transitions, expiry bound, honest outcomes and settlement; request limit; duplicate key and
oversized reply refusal. Trust domains: workload, broker, operator, provider.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-synthetic-slice`: adds lease lifecycle and operation firewall.

## Impact
Synthetic lab only. The lab state schema gains a column; lab volumes are disposable.
