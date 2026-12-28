## ADDED Requirements
### Requirement: Local operator page with separated roles
The page SHALL listen on loopback only, require a per-run token, and allow changes only with the operator token.

#### Scenario: Viewer attempts a change
- **WHEN** the viewer token asks to create or revoke a task or to stop the instance
- **THEN** the request is refused and nothing changes

#### Scenario: Another site or name reaches the port
- **WHEN** a request has another Host or Origin, or no valid token
- **THEN** it is refused before any instance operation

### Requirement: Metadata only
The page SHALL NOT receive or show a key, unseal share, token, backup or file content.

#### Scenario: Looking at the instance
- **WHEN** tasks, events or a simulation are requested
- **THEN** only metadata is returned, from volumes mounted read-only
