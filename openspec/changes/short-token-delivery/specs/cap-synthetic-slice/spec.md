## MODIFIED Requirements

### Requirement: Contained provider credential
The broker SHALL request exactly the authorized repository and permissions, SHALL NOT return the token
to the caller, except through the `token.issue` operation of `cap-short-token-delivery`, and SHALL report revocation as confirmed only after a denied follow-up read.

#### Scenario: Provider misbehaves
- **WHEN** the returned scope differs, issuance times out or revocation fails
- **THEN** return no result for a wrong scope, do not retry an ambiguous issuance and record `unknown` or `revocation_unconfirmed` rather than revoked
