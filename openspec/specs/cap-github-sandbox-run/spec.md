# cap-github-sandbox-run Specification

## Purpose
Bound how the slice is run against a private GitHub sandbox: who may start it, how the App key is handled, what
is returned and what a rehearsal may claim.

## Requirements

### Requirement: Owner-controlled handling of the App key
A live sandbox run SHALL be started on the owner's machine by the owner, or by an agent at the owner's
explicit request for that run. An agent SHALL NOT open, copy or transmit the key; it passes only the file path
to the run. The record of a run SHALL state who started it. The run SHALL import the key into disposable
non-exportable custody and SHALL refuse to run in CI or with a key stored inside the repository. This
delegation covers the private sandbox only and SHALL NOT apply to real use.

#### Scenario: Live run is attempted in CI
- **WHEN** live mode is started where CI is set
- **THEN** refuse before reading the key

#### Scenario: Agent was not asked
- **WHEN** an agent has no explicit request from the owner for this run
- **THEN** it does not start a live run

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
