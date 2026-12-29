## ADDED Requirements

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
