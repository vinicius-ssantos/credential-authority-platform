## MODIFIED Requirements

### Requirement: Residual risk of a single operator
Records SHALL state that no independent review happens and that an owner error or a compromised owner account is not caught by a second person. No stage and no production gate SHALL require independent or human review. Production SHALL require a dedicated automated security review of the release with every finding dispositioned and the owner's written acceptance of the residual risk. Automated or owner review SHALL NOT be recorded as independent or human review.

#### Scenario: Production qualification is requested
- **WHEN** the release lacks a dedicated security review with dispositioned findings or the owner's written acceptance
- **THEN** retain NO_GO for production

### Requirement: Independent recovery and qualification evidence
Before stage 3 is permitted, the enforcing boundary SHALL be independently recoverable, deny during uncertain state and produce evidence from negative and positive enforcement tests.

#### Scenario: Authority or evidence anchor is unavailable
- **WHEN** at stage 3 the enforcing boundary, trusted policy, evidence anchor or recovery state is unavailable or inconsistent
- **THEN** deny protected admission, retain NO_GO, and recover without relying solely on CAP-issued credentials

#### Scenario: Qualification is incomplete
- **WHEN** enforcement tests, isolation, recovery, exact evidence or security review required by stage 3 or production remain missing
- **THEN** mark stage 3 and production NO_GO

#### Scenario: Synthetic contract experiment passes
- **WHEN** a fixed-fixture model or disposable local Git experiment passes without a separately controlled operational authority
- **THEN** record its limited evidence separately, retain all unexecuted operational tests as NOT RUN and SHALL NOT grant authority or change NO_GO readiness
