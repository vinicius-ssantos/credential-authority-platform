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

### Requirement: Rotating a migrated value
The owner SHALL be able to change one entry of a migrated Secret from standard input. The value SHALL NOT be printed
or passed as an argument, and no workload SHALL be restarted unless the copy holds the new value.

#### Scenario: A value is rotated
- **WHEN** the owner rotates an entry of a migrated Secret
- **THEN** CAP and the copy hold the new value and the workloads naming the copy are restarted and awaited

#### Scenario: The copy was not updated
- **WHEN** the action does not apply the new value
- **THEN** the rotation fails and no workload is restarted
