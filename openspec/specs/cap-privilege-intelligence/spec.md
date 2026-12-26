# cap-privilege-intelligence Specification

## Purpose
Show which grants were never used, with evidence and limits, so a person can narrow them; never widen.

## Requirements

### Requirement: Reductions only, applied by nobody automatically
The tool SHALL suggest only removals of granted permissions or lower budgets, with their evidence, and SHALL NOT change any file.

#### Scenario: Denied requests
- **WHEN** an identity is denied
- **THEN** no permission is suggested for it

### Requirement: Caution with little or rare use
The tool SHALL report insufficient evidence below its thresholds, SHALL keep a permission used once, and SHALL state its limitations.

#### Scenario: Short history
- **WHEN** a permission was granted too recently or too few times
- **THEN** it is listed as insufficient evidence, not suggested

#### Scenario: Unverifiable audit
- **WHEN** either audit chain does not verify
- **THEN** no suggestion is produced
