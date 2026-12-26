# cap-gateway-read Specification

## Purpose
State what a gateway caller may read through CAP, as verified with a real gateway container and the lab broker.

## Requirements

### Requirement: Brokered read through the gateway
A gateway caller SHALL read a file only through the task mapped to that caller, without receiving or holding a provider token.

#### Scenario: Another caller's repository
- **WHEN** a caller asks for a repository outside its task
- **THEN** the broker refuses and no credential is issued

#### Scenario: Task revoked
- **WHEN** a task is revoked
- **THEN** the caller's next call is refused, with no cached answer

#### Scenario: Broker unavailable
- **WHEN** the broker does not answer
- **THEN** the call fails without a fallback credential
