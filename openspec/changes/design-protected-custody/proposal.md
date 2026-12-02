## Why
Prepare M2-02 (#8) protected custody design using the accepted OpenBao candidate, without treating M0 dev smoke as production evidence.
## What Changes
Define isolated signer, custody, bootstrap, metadata, backup/unseal and future qualification boundaries.
## Capabilities
### New Capabilities
- `cap-protected-custody`: protected signer and isolated custody requirements.
### Modified Capabilities
None.
## Impact
Design only. No real key, vault instance, policy deployment, import, provider operation or consumer change. M1-02 remains prerequisite.
