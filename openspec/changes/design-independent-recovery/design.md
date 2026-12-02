## Context
CAP threat model T05/T11/T13/T14/T18 and ADR 0007 require recovery outside CAP and containment at the provider. M0 smoke did not establish non-dev custody or restore.
## Goals / Non-Goals
Define recovery state transitions, independent evidence and acceptance criteria. Do not implement a live break-glass path, signing service or recovery credential in this draft.
## Decisions
Independently establish incident identity, affected scope and authority. Block affected operations and invalidate compromised issuing authority through the provider's independently authorized recovery path; reconcile outstanding grants separately. Quarantine restored artifacts and verify exact scope, integrity, trusted current policy, issuer/key state, revocations and non-rollbackable external evidence. A snapshot is not the authority for current permissions. Missing or stale independent evidence prevents activation. Require negative old-key issuance and positive replacement controls where compromise is implicated, plus separate verification of affected grants. Use explicit recovery stages and bounded resumption; preserve NO_GO on uncertain external outcome. Recovery objectives are proposed lab targets, not measured SLOs. See docs/security/independent-recovery-design.md.
## Risks / Trade-offs
Common host, administrative identity and backup compromise; monotonic anchor rollback, provider outage and incomplete enumeration of externally issued grants; false negatives from test outages; disclosure of backup or seal material. Do not extend authorization or weaken controls to meet a time target.
## Migration Plan
After #6/#7/#8 and scoped lab authorization, qualify independent recovery credentials, non-dev custody, evidence anchor, isolation and restore. Execute synthetic incident drills, then separately verify provider-specific invalidation/issuance/revocation in the M4/M5 sandbox before declaring the relevant provider recovery path qualified. If these require future milestones, record a limited M2 laboratory result and keep affected provider use NO_GO; do not close any unmet acceptance criteria. No production readiness until M15.
## Open Questions
Select independent backup/anchor and recovery topology, assess actual provider recovery APIs, enumerate outstanding grants, and measure RTO/RPO. Approve targets and operational scope through independent policy before execution.
