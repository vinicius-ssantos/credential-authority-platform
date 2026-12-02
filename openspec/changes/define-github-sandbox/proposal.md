## Why
Issue #4 (M0-03) defines the isolated GitHub App proof of concept before any live provider key or installation exists. M0-01 and M0-02 acceptance dependencies are complete; this design does not claim live provider qualification.

## What Changes
- Define selected-repository enrollment, permission matrix, protected signer procedure, typed read-only operations and negative tests.
- Define issuance, expiry, revocation and cleanup evidence with no token disclosure.

## Capabilities
### New Capabilities
- `github-sandbox-plan`: isolated GitHub App qualification plan.
### Modified Capabilities
None.

## Impact
Documentation only. No provider resource creation, keys, grants, production operations or consumer changes.
