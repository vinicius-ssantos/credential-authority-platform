# cap-workspace-sessions Specification

## Purpose
Bind a workspace session to one identity and task without giving the workspace either.

## Requirements

### Requirement: The workspace holds no authority of its own
A workspace SHALL hold no workload key, provider token or task id, and SHALL reach only its own session.

#### Scenario: Another workspace
- **WHEN** code tries another workspace's session, the broker, custody, the provider or the internet
- **THEN** the connection fails

### Requirement: The task is fixed by the session
A request SHALL NOT be able to choose the task or identity; expiry and revocation SHALL apply to running sessions.

#### Scenario: Task named in the request
- **WHEN** the request carries a task field
- **THEN** it is refused before the provider

#### Scenario: Expired or revoked
- **WHEN** the session's task is expired or revoked
- **THEN** the request is denied

### Requirement: Untrusted code gets data, not a session
Code run by the code sandbox SHALL reach no CAP component and hold no credential; a read it needs SHALL be done
outside it and only the result passed in.

#### Scenario: Attack from inside the sandbox
- **WHEN** sandbox code tries every address of the session, broker, custody, provider and the internet
- **THEN** every connection fails and no private key is readable
