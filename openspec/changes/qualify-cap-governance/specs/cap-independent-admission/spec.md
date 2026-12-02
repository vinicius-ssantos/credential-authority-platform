## ADDED Requirements

### Requirement: Independent admission before privileged implementation
CAP SHALL qualify a separately controlled integration and release boundary before privileged implementation or production operations; advisory CI, mergeable status and review comments alone SHALL NOT be considered enforced admission.

#### Scenario: No qualified admission authority
- **WHEN** branch admission is unavailable, advisory only, or the independent authority is not operational
- **THEN** retain NO_GO for privileged implementation and protected release; permit only scoped planning and synthetic non-privileged validation

#### Scenario: Developer controls its own qualification
- **WHEN** the candidate developer, untrusted runner or CAP runtime can modify the enforcing policy, signing authority, qualified ref or independent evidence
- **THEN** qualification SHALL fail and admission SHALL be denied

### Requirement: Exact evidence and atomic admission
The authority SHALL verify candidate identity, trusted policy and workflow, latest check and review evidence, freshness and operation identity before granting a bounded ref transition; it SHALL verify the actual outcome and reconcile uncertain results.

#### Scenario: Evidence or candidate is stale
- **WHEN** repository, ref, base, head, candidate, policy, workflow, attempt, evidence digest or validity does not match the independently trusted context
- **THEN** deny without advancing the qualified ref or issuing a release grant

#### Scenario: Admission is replayed or the outcome is ambiguous
- **WHEN** an operation is replayed, the ref has changed, or the authoritative outcome cannot be confirmed
- **THEN** deny reuse and reconcile actual state without retrying blindly or permitting direct-push fallback

### Requirement: Independent recovery and qualification evidence
The admission authority SHALL remain independently recoverable, deny during uncertain state and produce evidence from negative and positive enforcement tests before M1-02 acceptance.

#### Scenario: Authority or evidence anchor is unavailable
- **WHEN** the independent authority, trusted policy, evidence anchor or recovery state is unavailable or inconsistent
- **THEN** deny protected admission, retain NO_GO, and recover without relying solely on CAP-issued credentials

#### Scenario: Qualification is incomplete
- **WHEN** enforcement tests, isolation, recovery, exact evidence or independent review remain missing
- **THEN** keep issue #6 and its OpenSpec change open and mark privileged implementation and production NO_GO

#### Scenario: Synthetic contract experiment passes
- **WHEN** a fixed-fixture model or disposable local Git experiment passes without a separately controlled operational authority
- **THEN** record its limited evidence separately, retain all unexecuted operational tests as NOT RUN and SHALL NOT grant authority or change NO_GO readiness
