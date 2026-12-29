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
