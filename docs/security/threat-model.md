# Initial threat model (draft)

Assets: root keys, workload identity, policy integrity, grants, audit and recovery material. Actors: malicious agent, compromised runner/workload, insider, network attacker, compromised adapter/provider. Boundaries: client -> Gateway -> CAP -> isolated issuer/proxy -> provider; vault/recovery independent. Task claims untrusted until verified.

| Threat | Control | Verification |
|---|---|---|
| Confused deputy | Verified delegation, audience, resource | Cross-client negative tests |
| Stolen bearer | Short expiry, proxy-only, sender binding if supported | Replay/expiry tests |
| Scope escalation | Explicit scope, default deny, independent policy | Omitted/extra scope and 403 tests |
| Agent changes own authority | Separate security/release identities | Unauthorized policy/release tests |
| SSRF/exfiltration | Typed operations, fixed destinations, header/redirect controls | Adversarial payloads |
| Runner compromise | Per-job identity, separate host | Isolation/egress tests |
| TOCTOU merge | Exact SHA/ref and fresh signed evidence | Mutated SHA test |
| Rotation race | Durable state, idempotency, reconciliation | Crash/concurrency tests |
| Audit outage/tampering | Redaction, external anchor, fail closed critical writes | Tamper/outage tests |
| Backup rollback | Signed policy version, external reconciliation | Restore drill |
| Issuer compromise | Segmented keys, independent revoke | Incident drill |
| Provider outage | Bounded retries, no insecure fallback | Fault injection |

Residual risks: bearer until external revocation/expiry, provider scope granularity, privileged host compromise, availability, incomplete telemetry. M1 refines data flows and residual risk register.
