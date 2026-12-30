## ADDED Requirements

### Requirement: Values reach the cluster without appearing in arguments
The command SHALL pass values to the cluster on standard input only, and SHALL NOT take over another owner's Secret.

#### Scenario: Delivery
- **WHEN** the declared action runs with the values
- **THEN** the named Secret holds them and the deployment is restarted
