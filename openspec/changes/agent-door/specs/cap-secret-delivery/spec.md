## ADDED Requirements

### Requirement: An authenticated agent can ask only for declared actions
The door SHALL answer only requests carrying its token, SHALL offer only listing and running declared actions,
and SHALL listen only on a loopback or private address.

#### Scenario: No token
- **WHEN** a request lacks the token
- **THEN** it is refused and nothing runs
