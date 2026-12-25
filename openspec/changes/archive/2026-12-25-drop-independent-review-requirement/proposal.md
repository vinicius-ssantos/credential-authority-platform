## Why
On 2026-12-25 the owner asked to remove the independent review requirement: one person works on this
project, so the requirement can never be met and only blocks production qualification.

## What Changes
- No stage and no production gate requires independent or human review.
- Production requires a dedicated automated security review with dispositioned findings and the owner's
  written acceptance of the residual risk.
- Records still say that no independent review happened; automated review is never called independent.

Scope: the review requirement only. Stage 3 technical controls (protected branch, no agent
administration, owner-held recovery, restore without CAP) are unchanged.
Trust domains: owner, agents, repository.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-independent-admission`: removes the independent review requirement.
- `cap-foundation-governance`: rollout is blocked until qualification, no longer "independent" qualification.

## Impact
Admission rules change, so only the owner integrates it. Backlog, roadmap and config wording follow.
