# cap-protected-custody Specification

## Purpose
Bound how keys and provider credentials are held, used and recovered. Accepted on a synthetic lab only
(stage 1): independent bootstrap and recovery are not demonstrated and remain required for real use.

## Requirements

### Requirement: Separate protected custody identities
CAP SHALL keep key material and provider credentials inside protected custody/execution boundaries and separate independent bootstrap/recovery, administration, issuer and workload privileges.

#### Scenario: Unauthorized key access or policy mutation
- **WHEN** a workload, runner or signer identity attempts key export, cross-scope access, arbitrary signing or policy administration
- **THEN** deny and emit only sanitized evidence

#### Scenario: Credential or key reaches metadata boundary
- **WHEN** a payload contains raw key material, tokens or secret-bearing headers destined for metadata, logs, evidence or agent output
- **THEN** suppress or reject it without persisting the secret

### Requirement: Context-bound signing
The signer SHALL accept only an independently authorized typed request with approved key reference, purpose, algorithm, issuer scope and bounded payload; the general agent interface SHALL NOT expose signing primitives.

#### Scenario: Signing context is missing or incorrect
- **WHEN** key, environment, algorithm, task authorization or signing purpose is unknown, mismatched or stale
- **THEN** deny without requesting a signature

### Requirement: Independent bootstrap and protected recovery
Custody SHALL bootstrap without CAP-issued root credentials, protect seal and backup material outside untrusted execution, and require quarantine and independent reconciliation before restored state becomes active.

#### Scenario: Restore contains compromised or revoked authority
- **WHEN** restored key or grant state conflicts with independently established compromise, revocation or policy evidence
- **THEN** quarantine, replace compromised keys and deny affected operations until external containment and reconciliation are confirmed

#### Scenario: Custody isolation or seal dependency fails
- **WHEN** independent custody, TLS, seal, backup integrity or recovery cannot be verified
- **THEN** retain NO_GO for affected operations without fallback to plaintext or universal credentials
