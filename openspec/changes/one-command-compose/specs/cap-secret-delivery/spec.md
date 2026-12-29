## ADDED Requirements

### Requirement: A delivery round in one command leaves nothing open
The owner's Compose command SHALL stop the instance, remove the share file and clear the clipboard, whether or not
the delivery succeeded. It SHALL resume the runners it paused only when the instance stopped.

#### Scenario: Success and failures
- **WHEN** the run succeeds, names an unknown service or is given a wrong share
- **THEN** the cleanup happens and only success exits zero

#### Scenario: The instance cannot be stopped
- **WHEN** stopping fails
- **THEN** the runners stay paused, the command says how to recover and exits non-zero
