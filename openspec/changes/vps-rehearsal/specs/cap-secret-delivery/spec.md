## ADDED Requirements

### Requirement: The shared VPS holds no real secret until a service is named
CAP on the owner's VPS SHALL hold only synthetic values until a change the owner integrates names the service.

#### Scenario: Rehearsal
- **WHEN** CAP is rehearsed on the VPS
- **THEN** it uses synthetic values, publishes no public port and changes nothing outside its own instance
