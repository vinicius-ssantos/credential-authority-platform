## ADDED Requirements

### Requirement: Independently authorized incident containment
Recovery SHALL be independently authenticated, scoped and available without CAP, Gateway or CAP-issued credentials; it SHALL stop affected new grants and operations while containment is uncertain.

#### Scenario: CAP and Gateway unavailable
- **WHEN** a qualified incident recovery operation is necessary while CAP or Gateway is unavailable
- **THEN** use only the independently authorized recovery path, preserving scope, evidence and denial of affected operations

#### Scenario: Compromised issuing authority
- **WHEN** issuing credentials or authority are compromised or suspected compromised
- **THEN** independently invalidate the affected provider-side issuing authority, reconcile outstanding grants separately, replace compromised credentials and require provider-backed negative old-key issuance and positive replacement evidence before resuming affected operations

### Requirement: Restore quarantine and rollback resistance
Restored custody and metadata SHALL remain quarantined until integrity, current policy, key status, revocations, scope and freshness are independently established; restored state SHALL NOT define current authority.

#### Scenario: Backup predates revocation or issuer invalidation
- **WHEN** an authenticated current independent record shows a restored grant revoked or an issuer invalidated after the snapshot
- **THEN** deny affected use and never restore the revoked grant or compromised issuing authority into active use

#### Scenario: Independent evidence missing or rolled back
- **WHEN** the current independent record is unavailable, unverifiable, incomplete or older than the independently trusted minimum checkpoint
- **THEN** retain quarantine and NO_GO without defaulting to snapshot authority

### Requirement: Verified recovery and measured resumption
Recovery SHALL record independently verifiable outcomes, preserve honest external status and resume only after required controls and reconciliation are verified.

#### Scenario: External recovery outcome uncertain
- **WHEN** provider containment or grant reconciliation cannot be confirmed, or tests lack a healthy positive control
- **THEN** retain NO_GO for the affected scope and distinguish unsupported, pending, unknown and confirmed outcomes

#### Scenario: Recovery time target missed
- **WHEN** a measured recovery objective is exceeded or unmeasurable
- **THEN** record the failure or unknown outcome and do not bypass security gates to achieve the target

#### Scenario: Offline fixture experiment succeeds
- **WHEN** a disposable local metadata rollback experiment produces the expected quarantine or denial outcome
- **THEN** retain that limited evidence separately and do not claim independent recovery, provider containment or operational qualification
