# cap-local-real-secrets-scope Specification

## Purpose
Bound the use of the owner's own real secrets on the owner's computer.

## Requirements

### Requirement: Only the owner handles the local secrets of the owner's projects
The local instance SHALL hold secrets only of projects the owner owns, and no agent SHALL receive a value.

#### Scenario: A second project
- **WHEN** the owner imports the names of a second manifest
- **THEN** the owner runs the import and no agent reads the values or the `.env` file
