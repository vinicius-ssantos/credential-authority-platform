## ADDED Requirements

### Requirement: Agents never grant themselves
Autonomous access SHALL be limited to a delegation the owner granted, and no agent operation SHALL create or
widen one.

#### Scenario: Agent asks for more
- **WHEN** an agent requests an operation or repository outside its delegation
- **THEN** it is refused and recorded
