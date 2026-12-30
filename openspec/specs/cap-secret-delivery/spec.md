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
