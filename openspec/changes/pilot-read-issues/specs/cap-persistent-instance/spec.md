## MODIFIED Requirements

### Requirement: Pilot limits
With a real App the tool SHALL accept only read-only contents, issues and metadata, selected repositories equal to the declared one to three, and dates up to 2027-01-31; otherwise it SHALL leave no instance.

#### Scenario: Broader App
- **WHEN** the App has another permission, write access or another repository
- **THEN** the instance is destroyed

#### Scenario: Pilot over
- **WHEN** the end date has passed
- **THEN** init, start, grant and restore are refused
