## Context
CAP needs its own code/release authority before governing other workloads. GitHub remains the collaboration repository during planning; private-plan branch protection is unavailable. GAP's planned enforcement is a candidate, not an installed authority. AES is a draft standard, not an enforcement service.

## Goals / Non-Goals
Define machine-verifiable readiness and fail-closed admission with a separate trust boundary. No per-PR human approval is required by this design; scoped authorization and provider/service policy remain mandatory. No self-approval, bypass, production rollout, new credentials, or claim that a specification is an operational gate.

## Decisions
Prefer a qualified independently operated GAP authority for CAP's protected integration and release path if its contracts and readiness support CAP. Do not substitute the future M8 provider integration for the M1 admission prerequisite. Native GitHub rules remain an alternative only if available and qualified without unauthorized plan/visibility changes. Voluntary CI or a developer-owned local hook is not sufficient. Any alternate independent authority must be explicitly selected and qualified with equivalent adversarial evidence. Until then, only planning and synthetic non-privileged validation are allowed. Record every admission fact against immutable repository ID, ref, base/head/candidate and policy/workflow digests, trusted check attempt, independent review, expiry, operation ID and evidence anchor. Verify actual ref/artifact outcome; reconcile uncertainty without blind retry. See docs/security/governance-qualification.md.

## Risks / Trade-offs
Separate logical services on a shared privileged host may not provide independent control. GitHub writers can bypass advisory CI; no external authority can be claimed until negative tests and actual enforcement prove it. Authority outage must deny protected admission, not trigger direct-push fallback. An independent authority alone is not production security qualification.

## Migration Plan
With #37 integrated and dependencies closed, review ADRs and the governance contract. Qualify a separately controlled non-production admission path, test unauthorized/stale/tampered candidates and recovery, then record exact evidence and review before accepting M1-02. No changes to existing repositories or credential issuers as part of this assessment. Later M8 qualifies the CAP-to-GAP runtime integration; it does not retroactively satisfy M1.

## Open Questions
GAP readiness and enrollment, independent operator identities/hosting, evidence-anchor recovery, exact enforcement policy and supported transport; AES stable conformance profile remains pending.

## Non-privileged design experiments
Use fixed synthetic fixture comparisons and a disposable local Git compare-and-swap test to validate contract expectations. Model flags are not verified external facts; a local Git writer can bypass the intended path. Keep these experiments in tests only with no admission API, and never promote their outcomes to operational qualification.

## Revision 2026-12-25: sole-operator staging
The decisions above require a separately operated authority. The project has one operator, the named
candidate (GAP) is not operational and native branch protection is unavailable on the current plan, so
the requirement cannot be met and blocks all implementation. It is replaced by the staged requirement
in the spec. This RELAXES the rule for stages 1 and 2; #6 asked not to weaken protections, so the owner
decides by integrating this change. No enforced control is removed, because none is in place today.
Where this revision conflicts with earlier text or `docs/security/`, it prevails.

Alternatives: keep the rule and stop at design (the MVP cannot progress); add a second person (not
available); require native protection already at stage 1 (needs a paid plan or a public repository).
Rollback: revert the merge; the previous requirement returns.
