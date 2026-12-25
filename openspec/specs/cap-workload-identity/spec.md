# cap-workload-identity Specification

## Purpose
Bound how CAP verifies and registers workload and administrator identities. Accepted on a synthetic lab only
(stage 1); what the lab does not demonstrate is listed in `docs/security/workload-identity-design.md`.

## Requirements

### Requirement: Independently enrolled identity bindings
The registry SHALL bind a verified identity profile to exactly one enabled principal, project and environment under independent enrollment authority; a caller SHALL NOT establish or enlarge its own binding.

#### Scenario: Unknown or cross-project identity
- **WHEN** verified issuer/subject, identity profile or requested scope does not match exactly one enabled registry binding
- **THEN** deny without provider invocation or inferred fallback membership

#### Scenario: Workload requests administrative access
- **WHEN** a workload identity or credential is presented to an administrative interface
- **THEN** deny unless a separately verified administrative identity and independent authorization are present

### Requirement: Verified transport and assertion trust
CAP SHALL use configured trust roots, issuer-specific verification profiles, expected audience and bounded validity; caller headers and unverified token claims SHALL NOT constitute authentication.

#### Scenario: Untrusted or expired credential
- **WHEN** certificate or signature validation fails, issuer, audience, token type or algorithm is invalid, or required validity is expired or indeterminate
- **THEN** deny without exposing credential material or fetching attacker-selected key URLs

#### Scenario: Transport binding mismatch
- **WHEN** a sender-bound assertion is presented through a different verified certificate or transport identity
- **THEN** deny the assertion

### Requirement: Scoped replay protection and lifecycle
CAP SHALL atomically consume single-use assertions within their verified issuer/profile and validity context and fail closed on uncertain replay or registry state.

#### Scenario: Concurrent replay or revoked registration
- **WHEN** a single-use assertion is replayed concurrently or its binding is disabled or stale
- **THEN** at most one initial consumption succeeds and no disabled or uncertain binding authorizes a new operation

#### Scenario: Identity verified without operation authority
- **WHEN** authentication succeeds but independently verified task, delegation or operation policy is missing
- **THEN** deny the operation before provider invocation
