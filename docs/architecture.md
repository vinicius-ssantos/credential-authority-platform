# Architecture (proposed)

Five logical planes: identity/trust, governance/control, credential/execution, security intelligence, independent recovery. Start with Java 21+ Spring Boot modular backend, PostgreSQL metadata, OpenBao candidate for secret custody/signing and isolated issuer/proxy. Confirm during M0; no custom crypto. OPA and SPIRE candidates, not required in MVP.

## Trust boundaries
Verified workload identity (mTLS/OIDC), distinct admin identities, independent versioned policies evaluating actor, delegation, verified task, resource, operation, environment and budget. Isolated issuer requests explicit provider permissions and resource IDs. Typed proxy validates canonical destination and parameters, sanitizes response and records evidence. Git Authority qualifies exact commit/ref separately; Gateway enforces client/tool access. No token passthrough. Signer/vault isolated from untrusted runtime/runners; production dedicated trust zone. CAP bootstraps without Gateway or CAP-issued credentials.

## Domain and lifecycle
Project, Principal, Delegation, Task, Provider, Resource, Capability, PolicyVersion, Authorization, Lease, CredentialReference, Operation, Rotation, Revocation, AuditEvent. Distinguish authorization TTL, provider expiry and operation deadline. Internal requested/authorized/active/expired/revoking/revoked/failed; external pending/confirmed/unsupported/unknown tracked separately. Cache partitioned by identity, environment, policy, resource, scope and delegation. Reconcile unknown provider outcomes after crash; validate replacement before switch where safe; revoke old after confirmed cutover unless emergency. No raw secrets in metadata DB or LLM.

## Integration and quality
Federation first, proxy for agents, direct temporary delivery only to trusted workloads when necessary. REST typed operations first, MCP metadata and typed operations only. No arbitrary URLs. Provider contract explicitly declares issue/reissue/renew/revoke/rotate/validate/introspect. No unsupported operation advertised as automated; no 403 escalation. Zero unauthorized cross-project access in tests; zero raw secrets in LLMs; critical operations auditable; recovery and revocation tested; measure SLO/RTO/RPO before production. Pin dependencies and maintain SBOM. M15 gates production.
