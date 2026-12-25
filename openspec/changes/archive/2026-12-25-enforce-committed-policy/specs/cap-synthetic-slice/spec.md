## ADDED Requirements

### Requirement: Administered policy
The broker SHALL authorize only from the policy last committed by the separately authenticated
administrator, read on every request. A grant SHALL name an enrolled identity in its own project and
environment, only catalogued operations, and a bounded expiry. A provider refusal SHALL NOT lead to a
request for broader permission.

#### Scenario: Workload tries to grant itself
- **WHEN** a policy change is signed with a workload key
- **THEN** refuse it and leave the policy unchanged

#### Scenario: Policy file is edited, older or malformed
- **WHEN** the policy differs from the last committed version or does not match the exact schema
- **THEN** deny every operation until the committed policy is restored

#### Scenario: Task is revoked
- **WHEN** the administrator revokes a task
- **THEN** deny its next operation without a restart

#### Scenario: Provider refuses an operation
- **WHEN** the provider answers 403
- **THEN** report the failure without issuing a wider token
