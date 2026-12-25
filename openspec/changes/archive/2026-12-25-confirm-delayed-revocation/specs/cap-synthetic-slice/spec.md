## ADDED Requirements

### Requirement: Bounded revocation confirmation
The broker SHALL repeat the confirmation read within a bounded count and elapsed time while it is not denied, and SHALL
report a token as revoked only after the provider denies it.

#### Scenario: Revocation applies late
- **WHEN** a read is still accepted right after the revocation and denied within the window
- **THEN** report the revocation as confirmed

#### Scenario: Token stays accepted
- **WHEN** every bounded read is not denied
- **THEN** report `revocation_unconfirmed`
