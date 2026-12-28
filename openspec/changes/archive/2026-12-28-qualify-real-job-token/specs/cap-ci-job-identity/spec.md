## ADDED Requirements

### Requirement: The gate is qualified with real platform tokens
The repository SHALL test the gate with the job's own GitHub OIDC token and published keys, against the synthetic
provider, without writing the token to arguments, files or logs.

#### Scenario: Genuine token from an untrusted ref
- **WHEN** a pull request job presents its token to a rule pinned to a push on `main`
- **THEN** it is refused before the provider

#### Scenario: Trusted run
- **WHEN** a push to `main` presents its token
- **THEN** it reads once, a replay is refused, and after task revocation a new token is denied
