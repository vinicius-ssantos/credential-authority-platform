# cap-audit-restore-fixes Specification

## Purpose
Keep the audit checkpoint checked and restored instances free of old authority.

## Requirements

### Requirement: A rewritten delivery log is refused
CAP SHALL refuse to serve when the log differs from the last recorded hash or from the owner's checkpoint.

#### Scenario: A valid chain with other content
- **WHEN** the log before the checkpoint is replaced by another valid chain
- **THEN** reads are refused and no backup is written

### Requirement: A restore grants nothing by default
A restore SHALL revoke every task of the backup unless the owner asks to keep them.

#### Scenario: Default restore
- **WHEN** an instance is restored
- **THEN** a task of the backup receives nothing
