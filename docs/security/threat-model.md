# CAP threat model

Status: M1-01 threat-model design accepted; #2 accepted and closed. Date: 2026-12-02. All future-control tests below are NOT RUN unless a separate milestone records exact evidence. M0 discovery and synthetic OpenBao smoke tests do not qualify production security.

## Assets and adversaries

Assets: provider root keys, workload identities, delegation, signed policies and release evidence, scoped leases, provider tokens, operation payloads, audit records, recovery material, availability. Protect confidentiality, integrity, authorization, provenance and recoverability. The inventory only describes redacted reference counts.

Assume malicious or prompt-injected agents, compromised client credentials, untrusted code and runners, network attackers, malicious insiders, compromised CAP components, provider/adapter failures and stale or rolled-back state. Do not assume a trusted LLM, caller-supplied task metadata, private network, successful HTTP status alone, or logical isolation on a shared privileged host. A provider or host administrator may have powers outside CAP; those are explicit residual risks.

## Trust domains and data flows

| Flow | Source -> destination | Data and required boundary |
|---|---|---|
| F01 | Workload -> Gateway/CAP ingress | Verified mTLS/OIDC identity, requested typed operation, task reference; treat all caller claims as untrusted until validated |
| F02 | Ingress -> identity/task verification | Audience, issuer, expiry, delegation, replay state, exact registered project/environment; no caller-defined authority |
| F03 | Policy authority -> CAP control | Independently versioned policy, capability catalog and provenance; caller cannot mutate or sign policy |
| F04 | CAP control -> protected issuer | Narrow authorized lease request bound to verified actor, task, environment, policy and resource; no arbitrary requested scope |
| F05 | Issuer -> signer/vault | Sign-only or scoped custody request; no key export, no shared root token, no untrusted runner access |
| F06 | Issuer/executor -> provider | Exact provider endpoint/installation/resource, explicit least privilege; provider credential stays within protected zone |
| F07 | CAP -> typed executor -> caller | Revalidate authorization at execution, bounded operation and sanitized result; no raw credential passthrough to agents |
| F08 | CAP/issuer/executor -> independent evidence | Redacted correlation IDs, policy version, resource, outcome, exact SHA/ref where relevant; integrity and independent retention |
| F09 | Independent recovery -> provider/custody | Separately enrolled recovery identity, invalidate compromised issuing authority at provider, revoke/disable affected grants and reconcile; no dependency on CAP, Gateway or a CAP-issued token |
| F10 | Trusted workload -> provider (exception) | Only an independently approved narrowly scoped short-lived direct delivery when proxy/federation cannot satisfy use; never an LLM or untrusted runtime |

## Control invariants

- Default deny, verified identity and delegation; tenant/project/environment isolation; no self-grants or scope expansion on provider denial.
- Distinct administrative, runtime, issuer, signer, release and recovery identities. Authority must be independent in privileges and deployment, not merely module names. CAP must bootstrap without a CAP-issued credential.
- Use native identity where possible; provider secrets never enter metadata DB, agent context, workflow logs, evidence or source control. Keep raw provider responses inside the trusted executor and apply typed output schemas.
- Bind authorization and evidence to exact canonical resources, task, policy version, requested capability, nonce and relevant code revision. Check authorization again at execution; independent release admission must reject stale or mutated candidates.
- Separate CAP authorization expiry, provider expiry and operation deadline. Distinguish local deny from externally verified revocation. Do not retry ambiguous writes blindly or use weaker credentials as fallback.
- Deny critical writes when policy, evidence, audit or safety state is unavailable; explicitly classify permitted read-only degraded behavior in policy, never default allow.

## Threat-control-test matrix

| ID | Threat / affected flows | Required control | Future negative/fault test and expected result | Owner |
|---|---|---|---|---|
| T01 | Forged workload, wrong audience, replay (F01-F02) | Verified identity and task binding | Wrong issuer/audience/expired/replayed assertions denied; no provider call | #7 M2-01 |
| T02 | Confused deputy / cross-client resource (F01-F04) | Exact project, delegation, task and resource | Same operation with another client/project/environment denied | #10 M3-01, #18 M7-01 |
| T03 | Omitted or excess provider scope (F04-F06) | Explicit nonempty scope, subset, validated response | Omitted/unknown/excess permissions denied; no escalation on 403 | #11 M3-02, #12 M4-01 |
| T04 | Self-grant or policy rollback (F03-F04) | Separate policy authority and version integrity | Agent attempts policy/grant mutation or stale version denied | #10 M3-01, #6 M1-02 |
| T05 | Root key extraction or signer misuse (F05) | Protected signer, restricted use and isolated issuer | Unauthorized export/use denied; key never in agent/logs; independent provider-side invalidation of compromised issuer verified; replacement key works while old key cannot issue | #8 M2-02, #9 M2-03, #12 M4-01 |
| T06 | Stolen bearer or token leakage (F06-F07) | Proxy/federation first, short lifetime, redaction | Synthetic canary not disclosed; revoked/expired grant denied; provider outcomes verified | #14 M5-01, #15 M5-02, #16 M6-01 |
| T07 | SSRF, redirected credential or payload smuggling (F06-F07) | Fixed typed destinations and schemas | Unapproved host/redirect/header/payload denied without credential forwarding | #16 M6-01 |
| T08 | Compromised runner/untrusted code (F01,F05,F10) | Separate trust zones, ephemeral job identity and egress policy | Cross-workspace and untrusted workflow/ref attempts denied; no root access | #20 M9-01, #21 M9-02 |
| T09 | TOCTOU or stale merge evidence (F03,F08) | Independent qualification bound to exact SHA/ref | Mutated commit, ref, policy or stale evidence rejected | #19 M8-01, #6 M1-02 |
| T10 | Rotation races/duplicate side effects (F04,F06) | Durable lease state, idempotency and reconciliation | Concurrent requests/crash after external effect reconciled without double grant | #14 M5-01, #15 M5-02 |
| T11 | Revocation timeout or unsupported provider (F06,F09) | Local deny, honest external state and independent containment | Timeout/unsupported response recorded unconfirmed; local use denied; no false revoke | #13 M4-02, #15 M5-02 |
| T12 | Audit outage/tampering (F08) | Redacted evidence, independent anchor, critical write fail-closed | Modified/missing evidence rejected; audit outage blocks critical writes | #17 M6-02 |
| T13 | Backup rollback resurrects access (F03,F09) | Restore quarantine, policy/provider reconciliation | Restored previously revoked grant stays denied; compromised key cannot be restored into active custody | #9 M2-03, #29 M15-01 |
| T14 | Compromised issuer/insider (F04-F06,F09) | Segmented privileges, independent recovery, bounded installation scope | Stop affected grants; invalidate compromised issuing credential or authority at provider; reconcile outstanding grants; verify old issuer cannot issue and replacement works | #8 M2-02, #9 M2-03, #15 M5-02 |
| T15 | Provider outage, budget exhaustion or retry storm (F06) | Bounded retries, budgets, no insecure fallback | Rate limit/timeout triggers bounded failure and no escalation | #13 M4-02, #17 M6-02 |
| T16 | Permission drift or undocumented provider behavior (F03,F06) | Versioned catalog and observed scope reconciliation | Unknown capability/extra grant denied or flagged; no automatic expansion | #11 M3-02, #23 M10-02 |
| T17 | Dependency or release compromise (F03,F05,F08) | Pinned dependencies, isolated CI, independent admission | Unqualified artifact/review/attestation rejected before privileged rollout | #6 M1-02, #29 M15-01 |
| T18 | Circular bootstrap or recovery dependency (F09) | Independent provider/recovery identity and documented recovery | CAP and Gateway unavailable: recover without CAP-issued credentials or disabling authorization | #9 M2-03 |

## Residual risk register

| Risk | Disposition and qualification gate |
|---|---|
| R01 Provider bearer remains valid after local task expiry | Limit TTL/scope; reconcile/revoke where supported; M4/M5 verify actual provider behavior |
| R02 Shared privileged host or provider admin compromise | Logical modules insufficient; M2/M15 qualify physical/administrative isolation and recovery; otherwise NO_GO |
| R03 Provider scope granularity or unsupported revocation/introspection | Capability catalog, explicit unsupported outcomes; no unsupported operation advertised as automated |
| R04 Outage from fail-closed policy/custody/evidence | Define measured availability, RTO/RPO and restore drills in M2/M15; no insecure fallback |
| R05 Evidence blind spots and static inventory limitations | M10 discovery/drift and M15 adversarial review; absence of references is not proof of no credentials |
| R06 Independent admission unavailable | CAP main is unprotected on current private plan; CI advisory. Git Authority Platform README reports foundation in progress/NO_GO, no consumers or live merge. M1-02 must qualify a real independent boundary before privileged implementation; do not treat a planned integration as operational |
| R07 Comparative backend limitations | OpenBao dev smoke is not production evidence; protected key import, recovery, provenance and operational cost remain open; revisit alternatives on failure |

## Independent incident/recovery design

1. Independently authenticated recovery authority isolates affected identities/issuer and stops new affected grants; preserve redacted evidence and identify scope without exposing credentials.
2. Independently invalidate the compromised issuing credential or disable its provider-side issuing authority before restoring service. Revoking issued grants alone is insufficient; a copied signing key could still mint grants. If provider-side containment cannot be confirmed, remain NO_GO for the affected scope. Distinguish confirmed, pending, unsupported and unknown.
3. Reconcile and revoke or disable affected outstanding grants separately, including grants possibly issued outside CAP. Verify with provider evidence; local denial or key invalidation alone does not prove external grant revocation.
4. Restore policy and metadata in quarantine from verified artifacts. Restore only uncompromised custody material; compromised or suspect issuing keys must be replaced, never restored into active custody. Reconcile policy and grant versions, key status, revocations and provider state against independent evidence. Never resurrect a revoked grant or invalidated issuer.
5. Re-enroll fresh scoped identities where authorized. In a qualified isolated provider sandbox, require a negative test proving the old issuing key cannot issue new grants and a positive control demonstrating the replacement works, with provider-side evidence and no key disclosure. Distinguish authentication denial from timeout or provider outage. Verify external grants separately. Resume progressively only after qualified controls and exact release evidence; record measured recovery objectives and outstanding risk.
6. If independent recovery, issuing-authority containment or external grant reconciliation is unavailable or uncertain, remain NO_GO for the affected scope; do not bypass identity, signature or release controls.

## Design acceptance boundary

M1-01 accepts the threat model and traceability, not implementation. Every listed test remains assigned to its future milestone. M1-02 must verify ADRs and independent governance; M15 gates production. References: CAP ADRs 0002, 0004-0007, docs/architecture.md, docs/discovery/inventory.md, docs/discovery/ci-governance.md and the Git Authority Platform README (https://github.com/vinicius-ssantos/git-authority-platform). No provider keys or consumers modified.

## Acceptance evidence (2026-12-02)

PR #35 original review identified P1 compromised issuing authority containment. The correction at 308737763006d3a847f27c4468c542d1d2684d46 received [independent Codex code review](https://github.com/vinicius-ssantos/credential-authority-platform/pull/35#issuecomment-7344423582) without findings; the original thread was resolved. [PR CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46874512877) passed. Combined integration tree 4c2ee43221275a66708fc9e7dc39531783be2ba2 passed 8/8 existing unit tests, strict OpenSpec 5/5 and diff validation. Merge 3a811ba61242cec53ca795e64de0b6011345e880 passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46875106280). This is design and traceability acceptance, not evidence of live attack resistance, qualified issuing authority, independent admission, provider recovery or production readiness. Future threat-control tests remain NOT RUN. Close #5 only after the archival record is integrated and verified.
