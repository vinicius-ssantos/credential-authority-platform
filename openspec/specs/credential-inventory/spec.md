# credential-inventory Specification

## Purpose
Provide a redacted, commit-bound inventory of credential references for explicitly scoped repositories, preserving reproducibility and honest coverage without exposing credential values or inferring active permissions.

## Requirements

### Requirement: Redacted reference counts
The inventory SHALL emit only scoped project names, immutable commit IDs, aggregate fixed-marker file counts, status and known limitations.

#### Scenario: Synthetic secret appears in tracked source
- **WHEN** a fixed credential marker and synthetic secret value appear in tracked source
- **THEN** the report increments the category count without exporting source text, paths or values

#### Scenario: Secret paths or untracked configuration
- **WHEN** a marker appears only in an excluded secret path or untracked file
- **THEN** the marker SHALL NOT contribute to the counts

#### Scenario: Local attribute overrides
- **WHEN** working-tree attributes, repository-local info/attributes or local Git configuration change without a new commit
- **THEN** the same commit SHALL produce identical counts using isolated object access

### Requirement: Honest coverage
The inventory SHALL distinguish unavailable or failed scans from successful zero counts and SHALL NOT infer active credentials or effective permissions.

#### Scenario: Repository is unavailable
- **WHEN** the repository cannot be resolved as an exact local Git root
- **THEN** record unavailable with no counts and retain the coverage limitation

#### Scenario: Successful snapshot
- **WHEN** the repository scan succeeds
- **THEN** record the exact commit and explicitly state that runtime state and provider scopes are unknown
