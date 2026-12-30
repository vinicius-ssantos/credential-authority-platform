## ADDED Requirements
### Requirement: Migrating cluster Secrets
The migration SHALL store the entries of a Secret that a workload names, deliver them to a new Secret, verify that
the copy is identical, and SHALL NOT print a value, change the original or restart a workload.

#### Scenario: A Secret is migrated
- **WHEN** an Opaque Secret with text entries is migrated
- **THEN** its copy holds the same bytes under the same entry names and an action is declared for it

#### Scenario: The copy is not right
- **WHEN** applying fails or the copy differs
- **THEN** the grant is revoked and no action is declared
