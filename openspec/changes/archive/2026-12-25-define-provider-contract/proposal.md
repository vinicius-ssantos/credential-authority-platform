## Why
M4-02 (#13): issue, validate, revoke and rotate semantics were not written down, and a malformed
provider reply crashed the request without an audit record.

## What Changes
Treat any omitted, widened or malformed reply as a mismatch; retry revocation only, a bounded number of
times; document unsupported operations. Trust domains: broker, provider.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-synthetic-slice`: adds the provider contract.

## Impact
Synthetic lab only.
