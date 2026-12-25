# cap-foundation-governance Specification

## Purpose
Specify safe discovery, least privilege, provider qualification, evidence-bound delivery and independent recovery.

## Requirements

### Requirement: Safe credential discovery
The project SHALL inventory authorized credential metadata only and SHALL NOT expose raw secrets to agents, logs, issues or source control.

#### Scenario: Discovery identifies a credential reference
- **WHEN** an authorized scanner detects a reference or seeded secret
- **THEN** only redacted metadata and risk classification are recorded

#### Scenario: Scope is unknown
- **WHEN** a target is unauthorized or cannot be inspected safely
- **THEN** report unknown coverage and retrieve no secret value

### Requirement: Independent trust and least privilege
The architecture SHALL define independent identity, policy, issuer and recovery authorities with default-deny access and no universal master credential.

#### Scenario: Agent requests escalation
- **WHEN** an agent requests permission beyond approved policy
- **THEN** deny the request without granting privileges

### Requirement: Provider capability qualification
The project SHALL document provider-supported issue, expiry, revocation and rotation semantics before integration qualification.

#### Scenario: Provider cannot confirm revocation
- **WHEN** a provider does not support or confirm revocation
- **THEN** record unsupported or unconfirmed rather than revoked

### Requirement: Evidence-bound delivery
Every semantic change SHALL include OpenSpec requirements, tasks, acceptance tests and traceable evidence; production rollout SHALL remain blocked until independent qualification.

#### Scenario: Change has incomplete evidence
- **WHEN** required evidence or review is missing
- **THEN** keep the change open and do not archive as complete

#### Scenario: Branch admission is not enforced
- **WHEN** the repository cannot enforce branch rules
- **THEN** record the limitation, retain exact-head review and validation evidence, and SHALL NOT claim independently enforced admission

### Requirement: Independent recovery
The architecture SHALL specify a recovery path not dependent solely on CAP-issued credentials.

#### Scenario: CAP is unavailable
- **WHEN** CAP cannot authenticate or issue credentials
- **THEN** independent recovery remains available without disabling authorization controls
