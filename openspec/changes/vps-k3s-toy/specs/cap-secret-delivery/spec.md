## ADDED Requirements

### Requirement: The cluster rehearsal stays in its own namespace
A rehearsal in the VPS cluster SHALL create objects only in the `cap-rehearsal` namespace, with synthetic values,
and SHALL delete that namespace at the end.

#### Scenario: Failure
- **WHEN** a step fails
- **THEN** the namespace is still deleted
