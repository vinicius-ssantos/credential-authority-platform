## ADDED Requirements

### Requirement: A file is emptied only when nothing changes
The onboarding tool SHALL leave a value out of `.env` only when every recreated container receives exactly the
variables it had before, and SHALL otherwise restore the file.

#### Scenario: The service receives the values through CAP
- **WHEN** the recreated containers have the same variables
- **THEN** the listed values stay empty in the file

#### Scenario: The service reads the file itself
- **WHEN** the containers differ with the values emptied
- **THEN** the file is restored byte for byte

### Requirement: Secrets left outside are reported by name
The watch tool SHALL report files and variable names that hold a secret, and SHALL NOT print a value.

#### Scenario: A template file
- **WHEN** a file is an example or lives under a dependency folder
- **THEN** it is not reported
