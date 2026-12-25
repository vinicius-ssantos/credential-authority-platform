## ADDED Requirements

### Requirement: Provider contract
The broker SHALL treat an issuance reply with omitted, widened or malformed scope or lifetime as a
refusal and revoke the token, SHALL NOT retry issuance, SHALL bound revocation retries and report an
unconfirmed outcome as such, and SHALL NOT fall back to another credential.

#### Scenario: Reply is malformed
- **WHEN** the reply lacks or garbles scope or expiry
- **THEN** deny with a recorded reason and revoke the token

#### Scenario: Revocation keeps failing
- **WHEN** every bounded attempt fails
- **THEN** report `revocation_unconfirmed`

#### Scenario: Issuance is refused
- **WHEN** the provider rejects the request
- **THEN** deny without any other credential
