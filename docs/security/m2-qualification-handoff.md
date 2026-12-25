# M2 qualification handoff ? NO_GO

> Admission gating below is superseded by the staged requirement in the `cap-independent-admission` spec (2026-12-25). Operational test status is unchanged.

Date: 2026-12-02. Scope: Secure foundation and recovery (#7/#8/#9). Do not advance to M3 on the strength of design review or local fixture evidence. M1-02 (#6) remains open; M2 has 0/3 issues closed.

## Verified evidence and blockers

| Item | Evidence | Disposition |
|---|---|---|
| M1-02 assessment | #38 merged c3aac8a7b5c78b7140113ca46d6c9048b7d7001d; post-merge CI 46882928142 PASS | 12 GOV operational tests NOT RUN |
| M2-01 / M2-02 design | #39 merged 8f2de7a1beaab3fb365597cf456782cfe75ec665; post-merge CI 46885596744 PASS | ID and VAULT 20 operational tests NOT RUN |
| M2-03 design / rollback fixture | #40 merged 09bdf334a5f1530742dc6f95e541dc7212296a1e; post-merge CI 46888170496 PASS | 12 REC operational tests NOT RUN |
| Native branch protection | CAP main unprotected, branch rules API HTTP 403 at 09bdf334a5f1530742dc6f95e541dc7212296a1e | No native enforced admission |
| GAP | main bef7a15d7bacdc011c92003a94dc70adea048e5b; README says NO_GO; no consumer/live authority | Independent authority unavailable |

All three M2 designs have reviewed and integrated evidence. Design review is not a security review or an implementation acceptance. The local admission, rollback and replay fixtures exercise specific primitives; no real provider, vault recovery or identity issuer has been qualified. The M1 and M2 OpenSpec changes remain active, not archived.

## Resume sequence and exit evidence

1. Resolve #6 using an actual independently controlled and qualified admission boundary. Verify current GAP readiness, policy/role isolation, evidence provenance, scoped non-production enrollment, ref admission and all GOV scenarios. Do not accept issue closure alone as proof. No direct-push fallback, purchase, visibility change or deployment without scoped authorization.
2. Implement and qualify #7 only after #6: real trusted identity adapters, verified registry bindings, cryptographic tests, replay durability, outage denial and redacted evidence. Execute ID-01?ID-10, independently review exact commit and integrate before closing.
3. Implement and qualify #8 only after #6: pinned non-dev synthetic custody lab, TLS and role separation, signing restrictions, backup/unseal, no key or token disclosure. Execute VAULT-01?VAULT-10, with VAULT-10 a handoff not provider import proof. Independently review and close only scoped criteria.
4. After #7 and #8, run #9 scoped M2 lab: independent recovery identity, integrity-verified backup, quarantine, current trusted checkpoint, no revived revoked authority, measured recovery objectives and independently reviewed evidence. Exercise synthetic provider/issuer containment and ambiguity cases against an explicitly bounded lab capability; document precisely which external behaviors are not available.
5. Avoid a circular milestone dependency: M2 laboratory acceptance is not contingent on claiming live GitHub issuer operations before M4/M5. The actual provider-specific REC-03/04/09 tests remain separately gated by M4/M5; M2 must demonstrate the recovery contract in the qualified synthetic lab and record explicit unverified provider limitations, never mark those external cases PASS. If the M2 acceptance criteria themselves cannot be demonstrated, keep #9 open. No provider scope may resume without actual provider-specific evidence. M15 remains the production gate.
6. Close M2 only when #7/#8/#9 are completed against their scoped criteria, with exact evidence, review, successful post-merge CI and corresponding OpenSpec archives. Until then no M3 progression.

This handoff does not approve the proposed recovery time targets, waive any requirement or modify the independent authority. No external infrastructure or live credentials were created.
