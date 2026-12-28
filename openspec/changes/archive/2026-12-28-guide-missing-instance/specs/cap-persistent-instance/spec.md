## ADDED Requirements

### Requirement: Missing instance is reported
A command that needs an instance SHALL, when there is none under that name, say so and do nothing else.

#### Scenario: Grant before init
- **WHEN** no instance exists under the name
- **THEN** the command fails naming it and creates nothing
