# Initial issue backlog

Stable IDs independent of GitHub numbers. Every semantic change requires scoped OpenSpec, tests, commit-bound evidence and review. No issue complete merely because documented.

## [M0-01] Inventory credential references

- Milestone: M0
- Priority: P0
- Dependencies: None
- Scope: Map Gateway, Git Authority, Runtime, Workspace, runners, CertForge, VagaDeck, JobHunterAgent and deploy orchestrator; metadata only.
- Acceptance: Inventory schema, redacted fixtures, coverage/unknowns and no raw secrets.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M0-02] Benchmark vaults and native alternatives

- Milestone: M0
- Priority: P0
- Dependencies: None
- Scope: Compare OpenBao, Infisical and provider-native identity with synthetic data.
- Acceptance: Pinned versions, license/edition, test matrix, operator burden, adopt/build decision.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M0-03] Define GitHub sandbox PoC

- Milestone: M0
- Priority: P0
- Dependencies: M0-01, M0-02
- Scope: Design isolated test repo and minimal GitHub App, no live key yet.
- Acceptance: Permission matrix, root key procedure, issuance/revocation test plan.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M1-01] Threat model and trust boundaries

- Milestone: M1
- Priority: P0
- Dependencies: M0-01
- Scope: Model malicious agents, confused deputy, runners, issuers, insiders, outages, replay and rollback.
- Acceptance: Data flows, threat-control-test matrix, residual risks and independent recovery.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M1-02] OpenSpec and governance acceptance

- Milestone: M1
- Priority: P0
- Dependencies: M0-02, M1-01
- Scope: Review proposed ADRs, evidence requirements, branch/CI protections and engineering standard alignment.
- Acceptance: Strict OpenSpec, independent review evidence where available, traceable requirements; do not weaken protections.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M2-01] Workload identity and project registry

- Milestone: M2
- Priority: P0
- Dependencies: M1-02
- Scope: Verify project/workload/environment identities through mTLS/OIDC and distinct admin identity.
- Acceptance: Cross-project, invalid issuer/audience, replay and expired identity denied.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M2-02] Vault and protected signer

- Milestone: M2
- Priority: P0
- Dependencies: M1-02
- Scope: Evaluate isolated custody/sign-only capabilities, no universal root token.
- Acceptance: Synthetic key isolation, metadata-only DB, no secrets in logs; documented backup/unseal.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M2-03] Independent recovery and incident response

- Milestone: M2
- Priority: P0
- Dependencies: M2-01, M2-02
- Scope: Establish break-glass, restore and root-key compromise playbooks outside CAP.
- Acceptance: Restore evidence, no resurrected revoked grants; measured recovery targets.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M3-01] Deterministic contextual authorization

- Milestone: M3
- Priority: P0
- Dependencies: M2-01
- Scope: Model identity, delegation, task, resource, policy, operation, environment and budget.
- Acceptance: Default deny, no self-grant, verified context and policy version tests.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M3-02] Provider capability catalog

- Milestone: M3
- Priority: P0
- Dependencies: M3-01
- Scope: Map typed GitHub operations and permissions with native constraints and unsupported cases.
- Acceptance: Reviewed endpoint matrix, fail closed on unknowns, no 403-driven escalation.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M4-01] Isolated GitHub App issuer

- Milestone: M4
- Priority: P0
- Dependencies: M3-02, M2-02
- Scope: Use protected signer and explicit repository IDs and scope subset; opaque tokens.
- Acceptance: Sandbox issuance, reject omitted/excess scopes, no raw tokens in logs.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M4-02] Provider contract qualification

- Milestone: M4
- Priority: P0
- Dependencies: M4-01
- Scope: Define issue, renew/reissue, validate, revoke and rotate semantics; bounded retries.
- Acceptance: Mock and sandbox tests, no PAT fallback, honest unsupported outcomes.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M5-01] Lease lifecycle and reconciliation

- Milestone: M5
- Priority: P0
- Dependencies: M4-02
- Scope: Separate authorization, token and operation TTL; cache partitioning and crash recovery.
- Acceptance: State machine, idempotency/concurrency tests, unknown outcomes reconciled.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M5-02] Rotation and verified revocation

- Milestone: M5
- Priority: P0
- Dependencies: M5-01
- Scope: Validate replacement before switch where supported; emergency revoke and external confirmation.
- Acceptance: Fault tests, distinguish pending/confirmed/unsupported/unknown; no false revoke claims.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M6-01] Typed execution proxy

- Milestone: M6
- Priority: P0
- Dependencies: M5-01
- Scope: Allowlisted operations, canonical resource validation, no arbitrary destinations or raw tokens.
- Acceptance: SSRF, redirect, header and payload tests; protected refs enforced.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M6-02] Operation firewall and audit evidence

- Milestone: M6
- Priority: P0
- Dependencies: M6-01, M5-02
- Scope: Enforce budgets, rate limits, anti-replay, idempotency and tamper-evident audit.
- Acceptance: Adversarial tests, deny critical writes on audit failure, actor/task/policy correlation.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M7-01] Sandbox Gateway integration

- Milestone: M7
- Priority: P1
- Dependencies: M6-02
- Scope: Preserve client identity and delegation; separate OAuth audiences and upstream tokens.
- Acceptance: Cross-client tests, no token passthrough, reversible integration.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M8-01] Git Authority integration

- Milestone: M8
- Priority: P1
- Dependencies: M7-01
- Scope: Require independent signed qualification bound to exact repository/ref/commit.
- Acceptance: Reject mutated SHA, stale evidence and unqualified merge; rollback documented.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M9-01] Runtime and Dev Workspace integration

- Milestone: M9
- Priority: P1
- Dependencies: M8-01
- Scope: Bind sessions to verified task/workspace; isolate untrusted code from signer/vault.
- Acceptance: Cross-workspace denial, expired task tests, egress restrictions, no LLM secrets.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M9-02] CI runner federation and isolation

- Milestone: M9
- Priority: P1
- Dependencies: M8-01
- Scope: Prefer native GITHUB_TOKEN/OIDC; job identities and ephemeral runner evaluation.
- Acceptance: Reject untrusted workflow/ref/repo; no root keys on runners; compromise drill.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M10-01] Redacted discovery and inventory

- Milestone: M10
- Priority: P1
- Dependencies: M6-02
- Scope: Use vetted scanner on authorized references/history/config metadata.
- Acceptance: Seeded leak tests, no raw findings outside scanner, coverage/unknowns documented.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M10-02] Permission drift detection

- Milestone: M10
- Priority: P1
- Dependencies: M10-01
- Scope: Compare approved catalog and observed provider grants/usage.
- Acceptance: Detect excess/missing rights; report unsupported introspection; never expand rights.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M11-01] PostgreSQL and Cloudflare adapters

- Milestone: M11
- Priority: P2
- Dependencies: M6-02
- Scope: Qualify dynamic database grants and supported token rotation in sandbox.
- Acceptance: Independent contract/revocation tests and declared limitations.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M11-02] AWS, OpenAI, OAuth and Telegram strategies

- Milestone: M11
- Priority: P2
- Dependencies: M11-01
- Scope: Prefer federation; static/assisted exceptions when necessary.
- Acceptance: Test supported endpoints and enrollment, expiry/revocation; no unsupported UI automation.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M12-01] Privilege intelligence

- Milestone: M12
- Priority: P2
- Dependencies: M10-02
- Scope: Recommend reductions and policy changes with usage evidence.
- Acceptance: Rare-operation/false-positive tests, no automatic escalation, explain limitations.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M13-01] UI/UX discovery and prototype

- Milestone: M13
- Priority: P2
- Dependencies: M10-02
- Scope: Map onboarding, exceptions, simulation, incident and recovery flows using mock data.
- Acceptance: Prototype, accessibility/usability findings and notify owner before implementation.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M14-01] Administrative interface

- Milestone: M14
- Priority: P2
- Dependencies: M13-01
- Scope: Implement approved prototype, role separation and metadata-only views.
- Acceptance: Accessibility/auth tests, no secret reveal, safe simulated policy and incident controls.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M15-01] Security, resilience and supply-chain qualification

- Milestone: M15
- Priority: P0
- Dependencies: M9-01, M9-02, M11-02, M12-01, M14-01
- Scope: Pin dependencies, SBOM, scans, independent adversarial review, performance and restore.
- Acceptance: No open critical findings, measured SLO/RTO/RPO, signed evidence and runbooks.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.

## [M15-02] Progressive migration

- Milestone: M15
- Priority: P0
- Dependencies: M15-01
- Scope: Canary and staged adoption; no production migration before qualification and scoped authorization.
- Acceptance: Verified rollback, compatibility, monitoring, revocation after cutover; track exceptions.
- Evidence: PR, OpenSpec change, exact commit, tests, review and residual risks.
