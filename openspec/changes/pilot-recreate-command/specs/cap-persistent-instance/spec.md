## ADDED Requirements

### Requirement: The pilot is recreated by one owner command
The command SHALL pause the runners, recreate the pilot, hand the new share to the owner and stop the instance
before resuming the runners.

#### Scenario: Enrollment fails
- **WHEN** init fails
- **THEN** the key file is kept, the runners resume and the command exits non-zero

#### Scenario: The instance cannot be stopped
- **WHEN** stopping fails
- **THEN** the runners stay paused and the command says how to recover
