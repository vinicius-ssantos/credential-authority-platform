## ADDED Requirements

### Requirement: The owner can store listed variables from a .env file
CAP SHALL store exactly the names a manifest lists, or none of them, without changing the file or showing a value.

#### Scenario: Import
- **WHEN** every listed name has an unambiguous value in the file
- **THEN** all are stored and delivered exactly as written

#### Scenario: Refused
- **WHEN** a listed name is missing, empty or ambiguous
- **THEN** nothing is stored and the message names the variable, not its value
