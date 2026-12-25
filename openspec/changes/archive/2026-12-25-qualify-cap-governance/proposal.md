## Why
Issue #6 (M1-02) requires ADR review, OpenSpec traceability and independently enforced admission. CAP's private main is currently unprotected; its CI and reviews are advisory. Git Authority Platform (GAP) is not operational. The M1 gate cannot be accepted by documentation or CI alone.

## What Changes
- Record pinned external governance references, observed protection state and ADR readiness.
- Define an independent automated admission contract, negative qualification tests and recovery requirements.
- Preserve the block on privileged implementation until an independently controlled authority is actually qualified.

## Capabilities
### New Capabilities
- `cap-independent-admission`: independent automated release admission and evidence qualification requirements.
### Modified Capabilities
None.

## Impact
Assessment and qualification plan only. No authority deployment, registration, policy/permission changes, key creation, production operations or consumer modifications. M0 and #5 are closed following integration and post-merge validation of #37.

## Revision 2026-12-25
The project has a sole operator. The block above now applies to stage 3 (real use) and production;
synthetic and sandbox work follows the staged requirement in the spec. Effective only when the owner
integrates this revision.
