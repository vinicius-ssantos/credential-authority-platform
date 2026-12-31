# cap-independent-admission Specification

## Purpose
Define the staged admission rule for a sole operator and the controls that real use and production still require.

## Requirements

### Requirement: Staged admission for a sole operator
CAP SHALL gate work by the authority it can reach and record that no independent human review exists. Advisory CI, mergeable status and review comments alone SHALL NOT be considered enforced admission.

#### Scenario: Stage 1, synthetic only
- **WHEN** a change uses only synthetic identities, keys and provider in disposable environments
- **THEN** require CI passing on the exact head, automated review of that head with every finding dispositioned before integration, and integration authorized by the owner

#### Scenario: Stage 2, sandbox GitHub App
- **WHEN** work reaches a private sandbox GitHub App limited to synthetic repositories and read permissions
- **THEN** additionally require explicit owner approval to create the App and revocation available to the owner from provider settings without CAP

#### Scenario: Stage 3, real use
- **WHEN** work reaches a credential or resource that a consumer or production depends on
- **THEN** additionally require server-enforced protection of the integrated branch with required checks, no agent identity administering that branch, the App or recovery material, recovery material held by the owner outside agent reach, and a measured restore without CAP

#### Scenario: Synthetic implementation
- **WHEN** a change stays within stage 1 and its requirements are met
- **THEN** permit implementation and integration, including acceptance of M1 governance, and record review as automated

#### Scenario: Stage requirement is missing
- **WHEN** any requirement of the stage a change or operation reaches is missing
- **THEN** deny that stage and retain NO_GO for it

#### Scenario: Agent changes an admission rule
- **WHEN** a change alters these stages or the controls that enforce them
- **THEN** only the owner integrates it, and no agent integrates it

#### Scenario: Developer controls its own qualification
- **WHEN** at stage 3 the candidate developer, untrusted runner or CAP runtime can modify the enforcing policy, signing authority, qualified ref or independent evidence
- **THEN** qualification SHALL fail and admission SHALL be denied
- **AND** at stages 1 and 2, where this control is not available, records SHALL state its absence instead of denying on it

### Requirement: Residual risk of a single operator
Records SHALL state that no independent review happens and that an owner error or a compromised owner account is not caught by a second person. No stage and no production gate SHALL require independent or human review. Production SHALL require a dedicated automated security review of the release with every finding dispositioned and the owner's written acceptance of the residual risk. Automated or owner review SHALL NOT be recorded as independent or human review.

#### Scenario: Production qualification is requested
- **WHEN** the release lacks a dedicated security review with dispositioned findings or the owner's written acceptance
- **THEN** retain NO_GO for production

### Requirement: Exact evidence and atomic admission
At stage 3 the enforcing boundary SHALL verify candidate identity, trusted policy and workflow, latest check and review evidence, freshness and operation identity before granting a bounded ref transition; it SHALL verify the actual outcome and reconcile uncertain results.

#### Scenario: Evidence or candidate is stale
- **WHEN** repository, ref, base, head, candidate, policy, workflow, attempt, evidence digest or validity does not match the independently trusted context
- **THEN** deny without advancing the qualified ref or issuing a release grant

#### Scenario: Admission is replayed or the outcome is ambiguous
- **WHEN** an operation is replayed, the ref has changed, or the authoritative outcome cannot be confirmed
- **THEN** deny reuse and reconcile actual state without retrying blindly or permitting direct-push fallback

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

### Requirement: Code that runs with real values
Only the owner SHALL integrate a change to code that later runs with real values, under `deploy/` or `lab/cap/`.

#### Scenario: An agent prepares such a change
- **WHEN** a pull request changes code under `deploy/` or `lab/cap/`
- **THEN** the agent leaves its integration to the owner
