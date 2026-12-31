# cap-minor-review-findings Specification

## Purpose
Bound refusal records, containment of a remote identity, revocation timing and relay connections.

## Requirements

### Requirement: The owner can refuse a leaked remote identity
CAP SHALL refuse every request of the remote identity once the owner disables it.

#### Scenario: Disabled identity
- **WHEN** the owner runs `remote disable`
- **THEN** a remote request with a valid grant receives nothing

### Requirement: Refusals do not grow the log without limit
CAP SHALL record at most 30 refusals a minute for one certificate.

#### Scenario: A flood of bad requests
- **WHEN** one certificate is refused 100 times in a minute
- **THEN** every request is refused and 30 are recorded
