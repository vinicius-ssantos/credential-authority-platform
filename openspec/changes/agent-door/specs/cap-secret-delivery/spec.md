## ADDED Requirements

### Requirement: An authenticated agent can ask only for declared actions
The door SHALL offer only listing and running declared actions. Over HTTP it SHALL answer only requests carrying its
token and listen only on a loopback or private address. Over standard input it SHALL open no listener, and whoever
can start it is admitted.

#### Scenario: No token
- **WHEN** a request lacks the token
- **THEN** it is refused and nothing runs

#### Scenario: Standard input
- **WHEN** an MCP client starts the door over SSH with `--stdio` and runs a declared action
- **THEN** the reply carries the status and no value, and no port is opened
