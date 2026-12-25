## ADDED Requirements

### Requirement: Owner-only handling of the App key
A live sandbox run SHALL be started by the owner on their machine, SHALL import the key into disposable
non-exportable custody and SHALL refuse to run in CI or with a key stored inside the repository.

#### Scenario: Live run is attempted in CI
- **WHEN** live mode is started where CI is set
- **THEN** refuse before reading the key

### Requirement: Typed provider results
The broker SHALL return only declared result fields.

#### Scenario: Provider response carries a credential-bearing URL
- **WHEN** a content response includes a download URL with a token
- **THEN** the caller receives neither the URL nor the token

### Requirement: Rehearsal is not qualification
A rehearsal SHALL use a synthetic key and the emulator and SHALL report real GitHub behavior as not tested.

#### Scenario: Rehearsal passes
- **WHEN** every rehearsal check passes
- **THEN** no GitHub sandbox test is recorded as PASS
