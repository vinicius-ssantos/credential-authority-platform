## ADDED Requirements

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
The architecture SHALL deny new affected grants during compromise or ambiguous external state, retain independent provider recovery, and reconcile restored state against current policy and external revocation evidence.

#### Scenario: Restore contains a previously revoked grant
- **WHEN** restored metadata conflicts with newer independent evidence or provider revocation state
- **THEN** quarantine the grant and deny use until reconciliation without resurrecting revoked authority

#### Scenario: Provider revocation cannot be verified
- **WHEN** a timeout, unsupported capability or ambiguous response prevents confirmation
- **THEN** deny locally, preserve the unconfirmed external outcome and escalate through the independent recovery path

### Requirement: Protected evidence and operation data
The architecture SHALL minimize credential exposure, constrain provider destinations and operations, and bind redacted audit evidence to verified context, policy and relevant code revision.

#### Scenario: Operation attempts to disclose a credential or target an unapproved destination
- **WHEN** a request or response violates the typed contract or data boundary
- **THEN** deny or suppress the affected payload without releasing raw credentials and record a sanitized event
