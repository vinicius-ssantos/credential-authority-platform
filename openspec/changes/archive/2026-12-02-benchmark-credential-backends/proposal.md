## Why
M0-02 requires a reproducible comparison before selecting a credential backend. Reuse mature primitives rather than build a vault.

## What Changes
- Compare candidate vaults and native mechanisms, editions, operating burden and limitations.
- Execute a disposable OpenBao capability smoke test using synthetic data.
- Document blocked or untested capabilities without implying qualification.

## Capabilities
### New Capabilities
- `credential-backend-evaluation`: evidence-bound backend selection.
### Modified Capabilities
None.

## Impact
Discovery tooling and documentation only. No production services, credentials, provider installations or consumer changes.
