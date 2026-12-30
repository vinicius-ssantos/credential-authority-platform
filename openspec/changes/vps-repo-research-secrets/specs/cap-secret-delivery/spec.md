## ADDED Requirements

### Requirement: Only the named secrets of the named service
CAP on the owner's VPS SHALL hold real values only for the names this stage lists, handled by the owner alone.

#### Scenario: Agent action
- **WHEN** an agent asks for the declared action
- **THEN** it receives a status and no value

#### Scenario: Way back
- **WHEN** CAP cannot deliver
- **THEN** the sidecar can use its existing Secret again
