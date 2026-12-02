# cap-threat-model Specification

## Purpose
Define CAP trust boundaries, threat-control-test traceability, independent containment and recovery, and protected evidence requirements without treating future implementation as qualified.

## Requirements

### Requirement: Explicit independent trust boundaries
The architecture SHALL identify principals, data classes, trust boundaries and independent authorities; no consuming agent SHALL control its own grants, issuer, release or recovery authority.

#### Scenario: Unverified or mismatched context
- **WHEN** identity, delegation, task, environment, resource or policy evidence is missing, invalid or inconsistent
- **THEN** deny before provider invocation and record only redacted decision evidence

#### Scenario: Independent boundary is unavailable
- **WHEN** independent admission or custody isolation has not been qualified
- **THEN** retain NO_GO for affected privileged implementation and production rollout

### Requirement: Threat-control-test traceability
The threat model SHALL identify adversarial and failure scenarios, assign controls to stable implementation issues and specify negative-test outcomes and residual risks.

#### Scenario: A planned control has not been implemented
- **WHEN** a threat is mapped to a future control or test
- **THEN** preserve its unverified status and do not report mitigation as qualified

### Requirement: Independent containment and recovery
The architecture SHALL deny new affected grants during compromise or ambiguous external state, retain independent provider recovery, require verified provider-side containment of compromised issuing authority, and reconcile restored state against current policy and external revocation evidence.

#### Scenario: Restore contains a previously revoked grant
- **WHEN** restored metadata conflicts with newer independent evidence or provider revocation state
- **THEN** quarantine the grant and deny use until reconciliation without resurrecting revoked authority

#### Scenario: Provider revocation cannot be verified
- **WHEN** a timeout, unsupported capability or ambiguous response prevents confirmation
- **THEN** deny locally, preserve the unconfirmed external outcome and escalate through the independent recovery path

#### Scenario: Issuing credential is compromised
- **WHEN** an issuing key or credential is compromised or suspected of compromise
- **THEN** independently invalidate it or disable its issuing authority at the provider, replace rather than restore the compromised credential, reconcile outstanding grants separately, and require a provider-backed negative issuance test for the old credential and a positive replacement control before resuming affected operations

#### Scenario: Issuing authority containment cannot be confirmed
- **WHEN** independent provider-side invalidation or the negative issuance test is unsupported, unavailable or inconclusive
- **THEN** retain NO_GO for affected operations and do not restore compromised credentials or claim containment

### Requirement: Protected evidence and operation data
The architecture SHALL minimize credential exposure, constrain provider destinations and operations, and bind redacted audit evidence to verified context, policy and relevant code revision.

#### Scenario: Operation attempts to disclose a credential or target an unapproved destination
- **WHEN** a request or response violates the typed contract or data boundary
- **THEN** deny or suppress the affected payload without releasing raw credentials and record a sanitized event
