## Context
CAP must independently establish who is calling and which registered scope applies. Gateway routing or a claimed project does not confer authority.
## Goals / Non-Goals
Specify identity verification and registry boundaries for M2-01. Do not implement a token issuer, verifier service, PKI, consumer integration or authorization policy in this draft.
## Decisions
Use a versioned independently controlled registry. Match verified issuer/subject and approved authentication profile to exactly one enabled principal, project and environment. Separate workload and administrative profiles and audiences. Verify mTLS at the trusted endpoint and cryptographic JWT validation using established libraries, explicit algorithms and trusted issuer keys. Do not trust caller-supplied certificate or identity headers. Use bounded single-use task/exchange assertions, atomically consume assertion IDs in the scoped replay store and distinguish reusable access tokens from one-time assertions. An authenticated principal still requires separately verified delegation, task and policy for every privileged operation. See docs/security/workload-identity-design.md.
## Risks / Trade-offs
Revocation and key rotation latency, replay state loss, clock skew, shared trust roots, stale registry and identity federation outages. Fail closed on uncertain trust.
## Migration Plan
After #6 qualifies, implement in isolated non-production fixtures, test cryptographic verification and adversarial cases, obtain independent review and integrate before accepting #7.
## Open Questions
Select exact supported identity profiles, libraries, key rotation overlap, clock bounds and independent enrollment authority during implementation. No default trust in any external issuer.

## Offline storage experiment
A disposable SQLite fixture may exercise unique consumption, cross-connection concurrency, restart durability and storage faults. It is not the selected production replay store, does not authenticate assertions, and cannot qualify distributed isolation, trusted time, replay-store recovery or enrollment. All ID operational scenarios remain NOT RUN.
