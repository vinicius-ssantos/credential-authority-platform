## MODIFIED Requirements

### Requirement: Evidence-bound delivery
Every semantic change SHALL include OpenSpec requirements, tasks, acceptance tests and traceable evidence; production rollout SHALL remain blocked until qualification.

#### Scenario: Change has incomplete evidence
- **WHEN** required evidence or review is missing
- **THEN** keep the change open and do not archive as complete

#### Scenario: Branch admission is not enforced
- **WHEN** the repository cannot enforce branch rules
- **THEN** record the limitation, retain exact-head review and validation evidence, and SHALL NOT claim independently enforced admission
