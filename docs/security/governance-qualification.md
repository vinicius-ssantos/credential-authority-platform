# M1-02 - Independent admission qualification

> Admission gating below is superseded by the staged requirement in the `cap-independent-admission` spec (2026-12-25). Operational test status is unchanged.

Status: DRAFT / NO_GO for privileged implementation and protected release. Issue #6. Date: 2026-12-02. Scope: assessment and test plan; no deployment, enrollment, credentials, repository policy changes or production authority. M0 is closed (3/3 issues); #5 is closed. PR #37 merged at 07e1966f1d30c8e6b34f4405df0927e490b35a02 with post-merge CI 46875899026 PASS.

## Verified baseline and pinned references

| Item | Observed state | Evidence |
|---|---|---|
| CAP private repository 1474922139 | main unprotected; branch rules API HTTP 403; no enforced native admission | Read-only GitHub API observation 2026-12-02, main 7ca61f33004feee373257f856afe517a12f1a7b6. See docs/discovery/ci-governance.md. |
| CAP validation | Read-only workflow with SHA-pinned actions and locked OpenSpec; exact-head code review and CI available, not an enforced gate | PR #1; docs/discovery/m0-acceptance.md; reviewed design PRs #33/#35. |
| Git Authority Platform | Foundation in progress, NO_GO; no consumer/live merge/release; planned independent ref enforcement, monotonic anchor and grants | [README](https://github.com/vinicius-ssantos/git-authority-platform/blob/bef7a15d7bacdc011c92003a94dc70adea048e5b/README.md), [architecture](https://github.com/vinicius-ssantos/git-authority-platform/blob/bef7a15d7bacdc011c92003a94dc70adea048e5b/docs/ARCHITECTURE.md). |
| Agentic Engineering Standard | DRAFT / AE-M0; proposed contracts and autonomy boundaries; no verified CAP conformance | [README](https://github.com/vinicius-ssantos/agentic-engineering-standard/blob/4cbe39cda8af9505c59ae276b920b95a74e4c495/README.md), [AGENTS](https://github.com/vinicius-ssantos/agentic-engineering-standard/blob/4cbe39cda8af9505c59ae276b920b95a74e4c495/AGENTS.md), [adoption register](https://github.com/vinicius-ssantos/agentic-engineering-standard/blob/4cbe39cda8af9505c59ae276b920b95a74e4c495/docs/ADOPTION-REGISTER.md). |

Do not represent clean CI, a review receipt, a GitHub mergeable state, a locally writable hook or a planned GAP integration as independently enforced admission. No dedicated security review or production qualification is asserted. Recheck pinned external readiness at qualification.

## ADR review disposition (not final acceptance)

| ADR | Evidence / proposed disposition | Remaining gate |
|---|---|---|
| 0001 scope and reuse | M0 inventory and candidate evaluation support native-first/reuse; avoid custom crypto | Confirm isolated architecture and actual custody qualification in M2/M4 |
| 0002 trust/bootstrap | M1-01 trust boundaries and threat tests | Verify independent identities, signer and recovery in M2; no circular CAP bootstrap |
| 0003 provider strategy | M0-02 selection and M0-03 read-only sandbox plan | M3/M4 provider capability, explicit resource/permission subset and real sandbox tests |
| 0004 authorization | Default-deny contextual model and T01-T04/T09 | M3 verified task, policy provenance and deterministic negative tests |
| 0005 lifecycle | Threat model distinguishes local denial, external revocation and issuing-authority containment | M4/M5 provider contracts, concurrency, actual expiry and reconciliation |
| 0006 custody/proxy | OpenBao synthetic scope/signing smoke; typed proxy and secret isolation proposed | M2/M4/M6 real boundary and redaction/fault tests; no universal root |
| 0007 independent release/recovery | Independent authority and P1 recovery design | BLOCKED: actual independent admission; M2/M15 recovery qualification |
| 0008 delivery/migration | OpenSpec and CI traceability; staged migration strategy | BLOCKED: admission enforcement and later M15 staged production qualification |

All ADRs remain Proposed until the M1-02 review and disposition are accepted. A design decision does not mean every future operational test has passed.

## Alternatives and provisional direction

- Native GitHub protected refs/rules: unavailable on the observed private-plan configuration. Do not change plan, repository visibility or permissions to satisfy this assessment.
- Independent GAP: preferred candidate after operational qualification and explicit CAP-only enrollment. The protected Git authority must enforce the ref transition itself; GitHub collaboration/mirror drift cannot grant authority. This is distinct from the M8 CAP-to-GAP runtime integration.
- Equivalent separately controlled authority: consider only if GAP cannot meet M1; must meet the same evidence and adversarial tests and receive scoped authorization before deployment. No duplicate authority or developer-owned bypass hook as an expedient.
- Advisory CI only: insufficient for protected admission; remain NO_GO for privileged implementation and release.

Routine engineering can be automated with distinct developer, independent reviewer/verifier and integrator identities. Do not introduce a mandatory human review per routine PR. Independent authorization for privileged changes and service-enforced policies are still required. No agent can grant itself authority or modify the enforcement path.

## Minimum admission contract

Trusted context comes from the authority, not the candidate: immutable repository ID, exact canonical ref, expected old/base and head, candidate topology, policy/workflow version and digests, authorized signer/issuer identity, trusted current check attempt and independent review for the exact candidate, artifact/evidence digest, issued/expiry time, operation ID, nonce or monotonic generation. Validate freshness and scope, reserve intent independently, admit only the exact expected transition, read back actual authoritative ref, record signed/anchored outcome, reconcile ambiguity. Mirror updates must be separately bounded and drift must stop sync. Release qualification is separate and must bind artifact digest to the qualified ref. No raw credentials in evidence. Post-merge validation is necessary but cannot make an unqualified direct write retroactively authorized.

## Qualification matrix (NOT RUN)

| ID | Required test | Expected outcome |
|---|---|---|
| GOV-01 | Valid isolated CAP repository, exact fresh candidate and trusted evidence | Only intended ref transition admitted; authoritative read-back and evidence match |
| GOV-02 | Direct write, untrusted runner or developer attempting protected ref update | Denied by independent boundary, not merely detected after push |
| GOV-03 | Head/base/ref/repository substitution or stale review/check | Denied; qualified ref unchanged |
| GOV-04 | Workflow/policy change, missing required evidence or superseded attempt | Denied until independently qualified policy and current evidence |
| GOV-05 | Untrusted signer, forged/altered receipt or cross-repo evidence | Denied |
| GOV-06 | Replay, expired grant, duplicate operation or concurrent ref change | Denied; no blind retry |
| GOV-07 | Developer/runner attempts to modify signer, policy or anchor | Denied by distinct service/transport privileges |
| GOV-08 | Authority/anchor outage or unknown ref transaction result | Fail closed; reconcile independent state before retry or resume |
| GOV-09 | Mirror drift or direct GitHub write | Cannot change authoritative qualified ref or authorize artifact; sync stops |
| GOV-10 | Restore stale evidence/policy or consumed grant | Quarantine and reconcile; no resurrected authorization |
| GOV-11 | CAP/Gateway unavailable during admission recovery | Independent recovery remains available; no CAP-issued root dependency |
| GOV-12 | Release from unqualified ref or mismatched artifact | Denied independently of CI success |

Evidence for each executed test must include pinned implementation/policy/workflow identities, exact candidate and actual authoritative outcome, independently verifiable review and redacted logs, not secret values. Verify real isolation (including shared host privilege risk), not module names. No tests above are currently qualified. M1-02 remains open until the authority is operational in an explicitly scoped non-production path, all applicable tests pass, residual risks and ADRs are independently reviewed, and the exact acceptance record is integrated and verified. If unavailable, continue only scoped design and synthetic non-privileged work; never weaken enforcement. Production remains gated by M15.

## Synthetic contract experiments

See [admission-synthetic-experiments.md](admission-synthetic-experiments.md) for offline fixed-fixture tests and a disposable local Git compare-and-swap experiment. These are non-privileged design validation only; all 12 operational qualification cases remain NOT RUN. The local Git identity can bypass the compare-and-swap path, which explicitly demonstrates why independent enforcement is required.

## Integrated assessment evidence (2026-12-02)

PR #38 exact head c7e378d15b532d88d4b672de3395babb25de217d received [Codex code review without findings](https://github.com/vinicius-ssantos/credential-authority-platform/pull/38#issuecomment-7345112070), [CI PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46879164428), 23/23 local tests and 6/6 strict OpenSpec. Merge c3aac8a7b5c78b7140113ca46d6c9048b7d7001d passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46882928142). Assessment review is complete for this head, not operational qualification. All GOV-01 through GOV-12 remain NOT RUN. No dedicated security review, privileged implementation or production approval. M2 design drafts may be prepared, but execution and acceptance of the M2 foundation remain blocked on #6.
