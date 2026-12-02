# github-sandbox-plan Specification

## Purpose
Specify an isolated GitHub App qualification plan with explicit read-only scope, independent credential custody, provider lifecycle tests and honest evidence without live authorization.

## Requirements

### Requirement: Isolated sandbox scope
The plan SHALL restrict the private App installation to explicitly enrolled synthetic repositories and read-only permissions, without real credentials during M0-03.

#### Scenario: Request exceeds sandbox scope
- **WHEN** the repository ID, installation, environment or permission map is missing or exceeds the approved scope
- **THEN** the issuer SHALL deny before contacting the provider

### Requirement: Protected enrollment and custody
The plan SHALL separate enrollment, signing and execution authorities, keep credentials out of agent-visible data, and require independent recovery.

#### Scenario: A key cannot be imported into protected custody
- **WHEN** key provisioning or custody verification fails
- **THEN** stop enrollment without a raw-key fallback

### Requirement: Provider lifecycle verification
The plan SHALL distinguish provider expiry, CAP task expiry, revocation confirmation, unsupported outcomes and ambiguous failures.

#### Scenario: Revocation is requested
- **WHEN** revocation receives provider confirmation and a private fixture read using the same token is denied
- **THEN** record confirmed revocation with metadata only

#### Scenario: Revocation outcome is unknown
- **WHEN** transport or provider errors prevent verification
- **THEN** deny subsequent local operations and retain an unconfirmed outcome for reconciliation

### Requirement: Honest evidence
The plan SHALL record exact code revision, test IDs, expected outcomes, execution status and residual risks without credential values.

#### Scenario: Tests have not been executed
- **WHEN** M0-03 only defines the test plan
- **THEN** mark provider tests NOT RUN and SHALL NOT assert qualification
