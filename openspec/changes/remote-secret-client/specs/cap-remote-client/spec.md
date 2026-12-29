## ADDED Requirements

### Requirement: A remote client has its own identity and reaches the instance privately
CAP SHALL publish the broker only on a private or loopback address, and SHALL give a remote client only what tasks
delegated to the remote identity list.

#### Scenario: Another machine
- **WHEN** the exported identity runs a program with a task delegated to it
- **THEN** the program receives the listed values

#### Scenario: Refusals
- **WHEN** the address is public or wildcard, the task is another workload's or revoked, or the signature is not
  the identity's
- **THEN** nothing is delivered
