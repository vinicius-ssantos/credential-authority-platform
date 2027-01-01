## ADDED Requirements

### Requirement: An enrolled workload can be verified without reading anything
`identity.verify` SHALL pass the same certificate, assertion, containment, registry, replay and task checks as any
operation, and SHALL require a task that lists it. It SHALL reach no provider, vault or database, SHALL NOT count
against the task's budget, and SHALL consume the assertion. The returned task expiry is an upper bound only.

#### Scenario: Verified caller
- **WHEN** an enrolled workload presents a fresh assertion for a task that lists `identity.verify`
- **THEN** it receives its principal, a correlation id and the task expiry, and no budget is used

#### Scenario: Replayed assertion
- **WHEN** the same assertion is presented again
- **THEN** it is refused

#### Scenario: Not delegated
- **WHEN** the task is revoked, expired, of another principal or does not list the operation
- **THEN** it is refused
