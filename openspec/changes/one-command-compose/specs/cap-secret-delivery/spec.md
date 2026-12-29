## ADDED Requirements

### Requirement: A delivery round in one command leaves nothing open
The owner's Compose command SHALL stop the instance, remove the share file, clear the clipboard and resume the
runners it paused, whether or not the delivery succeeded.

#### Scenario: Success and failures
- **WHEN** the run succeeds, names an unknown service or is given a wrong share
- **THEN** the cleanup happens and only success exits zero
