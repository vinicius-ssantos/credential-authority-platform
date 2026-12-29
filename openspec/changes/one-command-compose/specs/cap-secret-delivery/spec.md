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

#### Scenario: The share file cannot be removed
- **WHEN** another process holds the share file open
- **THEN** the command names the file to delete and exits non-zero after the rest of the cleanup

### Requirement: The share is written only to a new file outside the checkout
The command SHALL refuse, changing nothing, a folder inside the CAP checkout or an existing share file.

#### Scenario: Refused before writing
- **WHEN** the folder is inside the checkout or a share file already exists there
- **THEN** nothing is written, paused or unsealed, and an existing file is left as it was

### Requirement: A cleanup that did not happen is reported
The command SHALL exit non-zero, naming what is left to do, when the share file, the clipboard, the instance or a
paused runner could not be dealt with, or when a runner was running beside the instance.

#### Scenario: Runner not resumed, or started meanwhile
- **WHEN** a paused runner cannot be resumed, or a runner is running before the instance is stopped
- **THEN** the command names it and exits non-zero
