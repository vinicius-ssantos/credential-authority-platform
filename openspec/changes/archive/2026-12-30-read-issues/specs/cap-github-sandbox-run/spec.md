## ADDED Requirements

### Requirement: Issues are read under their own grant
CAP SHALL read a repository's open issues and a single issue only for a task that grants that operation on that
repository, with a token limited to `issues: read` and `metadata: read`, and SHALL return only declared fields.

#### Scenario: Listed and read
- **WHEN** a granted task lists issues or reads one
- **THEN** only number, title, state and body are returned as declared, no token is returned and the token is revoked

#### Scenario: A pull request
- **WHEN** the number read is a pull request
- **THEN** the request is refused, and the list never contains it

#### Scenario: Outside the grant
- **WHEN** the repository is not in the task, or the task grants only files
- **THEN** the request is refused without issuing a token
