# cap-secret-delivery Specification

## Purpose

Give a program the variables its delegated task lists, from custody and without a file, stating what is
recorded and what leaves CAP.

## Requirements

### Requirement: A program receives only the variables its task lists
CAP SHALL deliver values only for `project/NAME` pairs that the delegated task lists, and record names, never values.

#### Scenario: Granted delivery
- **WHEN** a program is started with a task that lists every name of its manifest
- **THEN** it has those values in its environment and the audit records the names

#### Scenario: Anything wider
- **WHEN** one name or the project is not listed, or the task is revoked or expired
- **THEN** nothing is delivered and the program is not started

### Requirement: Values are not shown by CAP's tools
CAP SHALL NOT print, log or audit a stored value, and SHALL NOT offer the owner a command that reads one.

#### Scenario: A whole life of a secret
- **WHEN** a value is stored, listed, delivered, backed up and restored
- **THEN** it appears in no tool output, broker log or audit entry

### Requirement: The shared VPS holds no real secret until a service is named
CAP on the owner's VPS SHALL hold only synthetic values until a change the owner integrates names the service.

#### Scenario: Rehearsal
- **WHEN** CAP is rehearsed on the VPS
- **THEN** it uses synthetic values, publishes no public port and changes nothing outside its own instance

### Requirement: The cluster rehearsal stays in its own namespace
A rehearsal in the VPS cluster SHALL create objects only in the `cap-rehearsal` namespace, with synthetic values,
and SHALL delete that namespace at the end.

#### Scenario: Failure
- **WHEN** a step fails
- **THEN** the namespace is still deleted

### Requirement: Values reach the cluster without appearing in arguments
The command SHALL pass values to the cluster on standard input only, and SHALL NOT take over another owner's Secret.

#### Scenario: Delivery
- **WHEN** the declared action runs with the values
- **THEN** the named Secret holds them and the deployment is restarted

### Requirement: Only declared actions run, and only status returns
The executor SHALL run only a command the actions file declares, and SHALL return no program output and no value.

#### Scenario: Declared action
- **WHEN** a declared action is requested and its task permits delivery
- **THEN** the command runs with the values and the reply is its status

#### Scenario: Anything else
- **WHEN** the name is not declared or delivery is refused
- **THEN** nothing runs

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

### Requirement: The owner can store listed variables from a .env file
CAP SHALL store exactly the names a manifest lists, or none of them, without changing the file or showing a value.

#### Scenario: Import
- **WHEN** every listed name has an unambiguous value in the file
- **THEN** all are stored and delivered exactly as written

#### Scenario: Refused
- **WHEN** a listed name is missing, empty or ambiguous
- **THEN** nothing is stored and the message names the variable, not its value
