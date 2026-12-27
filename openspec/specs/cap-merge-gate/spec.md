# cap-merge-gate Specification

## Purpose
Admit into a protected branch only the exact commit an automated, not independent, qualifier checked.

## Requirements

### Requirement: Exact commit admission
The hook SHALL move the protected branch only forward, and only with evidence signed by the configured key for that repository, ref, base, head, image and check.

#### Scenario: Mutated commit
- **WHEN** the commit changes after qualification
- **THEN** the push is refused

#### Scenario: Moved base
- **WHEN** the branch no longer is at the signed base
- **THEN** the push is refused

#### Scenario: Unqualified, deleted or rewritten
- **WHEN** evidence is missing, or the push deletes or rewrites the branch
- **THEN** the push is refused

### Requirement: Stale evidence
Evidence SHALL be refused outside its validity window, which SHALL NOT exceed one hour.

#### Scenario: Expired
- **WHEN** evidence has expired
- **THEN** the push is refused

### Requirement: Isolated automated check
The qualifier SHALL sign only after the configured check passes on exactly the commit's files, without network or key access, and SHALL NOT label evidence as independent or human review.

#### Scenario: Replacement ref
- **WHEN** a replacement ref points the commit at other content
- **THEN** the check still receives the commit's own files

#### Scenario: Attributes hide a file
- **WHEN** the commit marks a file export-ignore
- **THEN** the check still receives it
