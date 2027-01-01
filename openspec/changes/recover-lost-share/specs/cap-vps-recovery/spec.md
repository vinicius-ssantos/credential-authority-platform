## ADDED Requirements

### Requirement: Recovery reads only the copies in use
Recovery SHALL take values only from `cap-*` Secrets, SHALL write nothing to the cluster and SHALL be run by the owner.

#### Scenario: A value was rotated before the share was lost
- **WHEN** the original Secret holds the old value and the copy the new one
- **THEN** the new instance holds the new one

### Requirement: A new share is proven saved
The copy of a new share on the VPS SHALL be deleted only after the owner returns the same share.

#### Scenario: The saved item is wrong
- **WHEN** what the owner returns differs
- **THEN** the share is offered again and not deleted
