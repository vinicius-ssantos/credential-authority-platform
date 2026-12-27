## MODIFIED Requirements

### Requirement: Nothing granted and nothing unsealed by default
A new instance SHALL use the emulator unless the owner selects the pilot, SHALL hold no task, and after a restart SHALL issue nothing until the owner's share unseals custody.

#### Scenario: Wrong share
- **WHEN** another share is presented
- **THEN** custody stays sealed and reads are refused

## ADDED Requirements

### Requirement: Pilot limits
With a real App the tool SHALL accept only read-only contents and metadata, selected repositories equal to the declared one to three, and dates up to 2027-01-31; otherwise it SHALL leave no instance.

#### Scenario: Broader App
- **WHEN** the App has another permission or repository
- **THEN** the instance is destroyed

#### Scenario: Pilot over
- **WHEN** the end date has passed
- **THEN** init, start, grant and restore are refused
