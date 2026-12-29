# cap-postgres-grants Specification

## Purpose
State what a short-lived PostgreSQL login from custody may do and how it ends, as verified on a disposable
database, before CAP relies on it.

## Requirements

### Requirement: Least-privilege login
Each issuance SHALL create a distinct login limited to its role's tables, with a bounded lifetime and connection count.

#### Scenario: Statement outside the grant
- **WHEN** the login attempts a write, schema change, role change or another database
- **THEN** the database refuses it

### Requirement: Revocation ends access
Revocation SHALL refuse new logins, terminate open sessions and remove the role, and SHALL NOT report success when the database cannot be reached.

#### Scenario: Revoke with an open session
- **WHEN** a grant with an open session is revoked
- **THEN** the session ends and the same password no longer logs in

#### Scenario: Database unavailable
- **WHEN** revocation cannot reach the database
- **THEN** it fails and can be retried

### Requirement: Declared expiry behaviour
Expiry SHALL refuse new logins even without custody, and the survival of an open session while custody is unavailable SHALL be declared.

#### Scenario: Custody unavailable at expiry
- **WHEN** a lifetime passes while custody cannot act
- **THEN** new logins are refused from the database deadline, a few seconds after the lease, and the open session is
  ended once custody returns

### Requirement: Narrow issuer and rotation
The issuing token SHALL NOT read configuration, change roles, rotate the manager or revoke other roles' leases, and manager rotation SHALL retire the old password.

#### Scenario: Issuer token misused
- **WHEN** it attempts any of these
- **THEN** custody denies it

### Requirement: Database connections are verified TLS
Issued logins and custody SHALL reach PostgreSQL only over TLS that verifies the server name and CA.

#### Scenario: No TLS or unknown CA
- **WHEN** a connection is attempted without TLS, or the server does not verify against the expected CA
- **THEN** it fails

### Requirement: Database reads go through the broker
CAP SHALL run only named queries, on databases the delegated task names, with a login that never leaves the broker.

#### Scenario: Granted read
- **WHEN** an enrolled workload asks for a named query its task grants
- **THEN** it receives rows, the login is removed, and the audit records the lease

#### Scenario: Anything else
- **WHEN** the database, operation or task is not granted, or the request carries SQL
- **THEN** it is denied before a login is issued

#### Scenario: Removal fails
- **WHEN** the database does not come to refuse the login
- **THEN** the lease is recorded as unconfirmed, never as revoked
