# cap-synthetic-slice Specification

## Purpose
Specify the disposable synthetic execution of the MVP path and the limits of its evidence.

## Requirements

### Requirement: Disposable synthetic execution
The slice SHALL run only with synthetic identities, keys and a provider emulator, on internal
networks, and SHALL remove the resources it created.

#### Scenario: Lab run completes
- **WHEN** the driver finishes, successfully or not
- **THEN** no container, volume or network of that run remains

#### Scenario: Run is interrupted
- **WHEN** a CI lab job is cancelled or killed before its own cleanup finishes
- **THEN** a following step removes the resources carrying that job's scope and no other

### Requirement: Verified identity and default-deny policy
The broker SHALL authorize an operation only for a verified enrolled identity and a delegated task that
lists the operation and repository, and SHALL consume each assertion once.

#### Scenario: Identity or scope is not exactly granted
- **WHEN** the assertion is invalid, expired, replayed or bound to other content, or the principal, task, operation or repository is not granted
- **THEN** deny without any provider call

### Requirement: Contained provider credential
The broker SHALL request exactly the authorized repository and permissions, SHALL NOT return the token
to the caller and SHALL report revocation as confirmed only after a denied follow-up read.

#### Scenario: Provider misbehaves
- **WHEN** the returned scope differs, issuance times out or revocation fails
- **THEN** return no result for a wrong scope, do not retry an ambiguous issuance and record `unknown` or `revocation_unconfirmed` rather than revoked

### Requirement: Audit-anchored state
The broker SHALL record intent before a provider side effect and SHALL deny while the audit log is
unwritable, unverifiable, behind the operator checkpoint or inconsistent with its state, without
writing to either.

#### Scenario: Older state is restored
- **WHEN** state predating a consumed assertion is restored
- **THEN** every request is denied until the state is rebuilt from the log, after which the consumed assertion remains denied

### Requirement: Bounded evidence claims
Every lab report SHALL name the commit and list untested items, and a passing run SHALL NOT be recorded
as acceptance of a milestone, issue or independent control.

#### Scenario: All checks pass
- **WHEN** the lab reports PASS
- **THEN** issues #6 to #13 remain open until their own criteria are accepted

### Requirement: Administered policy
The broker SHALL authorize only from the policy last committed by the separately authenticated
administrator, read on every request. A grant SHALL name an enrolled identity in its own project and
environment, only catalogued operations, and a bounded expiry. A provider refusal SHALL NOT lead to a
request for broader permission.

#### Scenario: Workload tries to grant itself
- **WHEN** a policy change is signed with a workload key
- **THEN** refuse it and leave the policy unchanged

#### Scenario: Policy file is edited, older or malformed
- **WHEN** the policy differs from the last committed version or does not match the exact schema
- **THEN** deny every operation until the committed policy is restored

#### Scenario: Task is revoked
- **WHEN** the administrator revokes a task
- **THEN** deny its next operation without a restart

#### Scenario: Provider refuses an operation
- **WHEN** the provider answers 403
- **THEN** report the failure without issuing a wider token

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

### Requirement: Lease lifecycle
The broker SHALL move a lease only along defined transitions, SHALL record the latest moment its token could
work, and SHALL NOT report a token as revoked without provider confirmation.

#### Scenario: Unconfirmed token passes its bound
- **WHEN** an operator settles leases after the bound
- **THEN** it is recorded as expired and unconfirmed, not revoked

#### Scenario: Provider states no usable expiry
- **WHEN** the lease is unconfirmed
- **THEN** it stays unbounded

### Requirement: Operation firewall
The broker SHALL refuse ambiguous or untyped requests and oversized or redirected provider replies, and SHALL
limit requests per certificate without writing one audit record per refused request.

#### Scenario: Flood
- **WHEN** a client exceeds the limit
- **THEN** further requests are refused with no provider call

#### Scenario: Duplicate key in the body
- **WHEN** a request repeats a field
- **THEN** it is refused

### Requirement: Bounded revocation confirmation
The broker SHALL repeat the confirmation read within a bounded count and elapsed time while it is not denied, and SHALL
report a token as revoked only after the provider denies it.

#### Scenario: Revocation applies late
- **WHEN** a read is still accepted right after the revocation and denied within the window
- **THEN** report the revocation as confirmed

#### Scenario: Token stays accepted
- **WHEN** every bounded read is not denied
- **THEN** report `revocation_unconfirmed`
