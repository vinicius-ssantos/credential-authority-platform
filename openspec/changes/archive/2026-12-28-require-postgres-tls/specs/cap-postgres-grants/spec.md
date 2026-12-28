## ADDED Requirements

### Requirement: Database connections are verified TLS
Issued logins and custody SHALL reach PostgreSQL only over TLS that verifies the server name and CA.

#### Scenario: No TLS or unknown CA
- **WHEN** a connection is attempted without TLS, or the server does not verify against the expected CA
- **THEN** it fails
