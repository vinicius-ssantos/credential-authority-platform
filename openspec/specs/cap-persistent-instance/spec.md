# cap-persistent-instance Specification

## Purpose
Run CAP day to day on one machine, failing closed and restorable, without authorizing real credentials.

## Requirements

### Requirement: Nothing granted and nothing unsealed by default
A new instance SHALL use only the emulator, SHALL hold no task, and after a restart SHALL issue nothing until the owner's share unseals custody.

#### Scenario: Wrong share
- **WHEN** another share is presented
- **THEN** custody stays sealed and reads are refused

### Requirement: Restorable state
A backup with the share SHALL restore policy, audit and used budgets; the backup SHALL NOT contain the share.

#### Scenario: Instance lost
- **WHEN** the instance is destroyed and restored
- **THEN** an unexpired grant works within its remaining budget

### Requirement: Files outside the repository
The tool SHALL refuse to write a share or backup, inside the repository.

#### Scenario: Path in the checkout
- **WHEN** the path is inside the repository
- **THEN** the command fails
