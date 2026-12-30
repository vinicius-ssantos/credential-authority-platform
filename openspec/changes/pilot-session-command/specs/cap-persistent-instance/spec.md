## ADDED Requirements

### Requirement: A pilot session in one owner command
The command SHALL remove the share file after unlocking, and stop the pilot before resuming the runners.

#### Scenario: Wrong share
- **WHEN** the share does not unlock the pilot
- **THEN** no task is granted, the share file is removed and the command exits non-zero

#### Scenario: The instance cannot be stopped
- **WHEN** stopping fails
- **THEN** the runners stay paused and the command says how to recover
