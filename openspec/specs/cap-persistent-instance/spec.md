# cap-persistent-instance Specification

## Purpose
Run CAP day to day on one machine, failing closed and restorable, without authorizing real credentials.

## Requirements

### Requirement: Nothing granted and nothing unsealed by default
A new instance SHALL use the emulator unless the owner selects the pilot, SHALL hold no task, and after a restart SHALL issue nothing until the owner's share unseals custody.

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

### Requirement: Pilot limits
With a real App the tool SHALL accept only read-only contents and metadata, selected repositories equal to the declared one to three, and dates up to 2027-01-31; otherwise it SHALL leave no instance.

#### Scenario: Broader App
- **WHEN** the App has another permission or repository
- **THEN** the instance is destroyed

#### Scenario: Pilot over
- **WHEN** the end date has passed
- **THEN** init, start, grant and restore are refused

### Requirement: Missing instance is reported
A command that needs an instance SHALL, when there is none under that name, say so and do nothing else.

#### Scenario: Grant before init
- **WHEN** no instance exists under the name
- **THEN** the command fails naming it and creates nothing
