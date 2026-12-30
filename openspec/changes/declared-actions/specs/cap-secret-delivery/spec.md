## ADDED Requirements

### Requirement: Only declared actions run, and only status returns
The executor SHALL run only a command the actions file declares, and SHALL return no program output and no value.

#### Scenario: Declared action
- **WHEN** a declared action is requested and its task permits delivery
- **THEN** the command runs with the values and the reply is its status

#### Scenario: Anything else
- **WHEN** the name is not declared or delivery is refused
- **THEN** nothing runs
