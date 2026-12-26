## MODIFIED Requirements

### Requirement: Disposable synthetic execution
The slice SHALL run only with synthetic identities, keys and a provider emulator, on internal
networks, and SHALL remove the resources it created.

#### Scenario: Lab run completes
- **WHEN** the driver finishes, successfully or not
- **THEN** no container, volume or network of that run remains

#### Scenario: Run is interrupted
- **WHEN** a CI lab job is cancelled before its own cleanup finishes
- **THEN** a following step removes the resources carrying that job's scope and no other
