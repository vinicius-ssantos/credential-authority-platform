# cap-permission-drift Specification

## Purpose
Show the owner where provider grants differ from what approved policy needs, say what cannot be observed, and
never change a grant.

## Requirements

### Requirement: Excess and missing rights
The comparison SHALL report observed permissions and repositories that active approved tasks do not need, and needed ones that are not observed.

#### Scenario: Provider grants more than needed
- **WHEN** the installation has a higher permission level, an extra permission or all repositories
- **THEN** the status is `drift` and each excess is named

#### Scenario: Provider grants less than needed
- **WHEN** an active task needs a permission or repository that is not observed
- **THEN** the status is `drift` and it is listed as missing

### Requirement: Unsupported introspection is stated
The comparison SHALL state what could not be observed and SHALL NOT report it as matching.

#### Scenario: Repository list not supplied
- **WHEN** the selection is limited but no repository list is available
- **THEN** the status is not `in_sync` and the gap is named

### Requirement: Never expand rights
The comparison SHALL NOT change grants, issue a broader token or propose a change command.

#### Scenario: Missing right
- **WHEN** a needed right is missing
- **THEN** it is only reported

### Requirement: Usage from verified evidence
Unused approved operations SHALL be derived only from an audit log whose chain verifies.

#### Scenario: Audit log altered
- **WHEN** the chain does not verify
- **THEN** no comparison is reported
