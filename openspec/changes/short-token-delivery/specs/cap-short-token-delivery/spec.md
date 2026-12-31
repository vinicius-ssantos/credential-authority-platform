## ADDED Requirements

### Requirement: A token is delivered only within its task
CAP SHALL deliver a GitHub installation token only for the `token.issue` operation of a live task, limited to the
repositories and permissions of that task, and SHALL NOT let the request widen either.

#### Scenario: Request outside the task
- **WHEN** a request names a repository or permission the task does not list
- **THEN** it is refused and no token is issued

#### Scenario: Other task kinds
- **WHEN** a task for reading content or secrets asks for a token
- **THEN** it is refused

### Requirement: A delivered token is short and checked
CAP SHALL deliver only a token whose stated scope matches the task and that expires within one hour, and SHALL revoke
any other.

#### Scenario: Wider token from the provider
- **WHEN** the provider's answer states more scope or a longer life
- **THEN** nothing is delivered and the token is revoked

### Requirement: Delivery is recorded and never stored
CAP SHALL record the delivery before answering and SHALL NOT write the token to the audit log, state, output or disk.

#### Scenario: The record cannot be written
- **WHEN** the delivery cannot be recorded
- **THEN** nothing is delivered and the token is revoked

#### Scenario: Revoked task
- **WHEN** the owner revokes the task after a delivery
- **THEN** no new token is issued, and the delivered one is reported as expiring by time, not as revoked

### Requirement: Real delivery is opted into by the owner
An instance with a real GitHub App SHALL NOT deliver tokens unless the owner created it for that, under
`docs/security/pilot-real-use.md`, and SHALL deliver read permissions only.

#### Scenario: Pilot without the option
- **WHEN** a token task is granted on a pilot created without token delivery
- **THEN** it is refused
