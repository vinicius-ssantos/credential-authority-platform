# cap-redacted-discovery Specification

## Purpose
Let the operator find leaked-secret counts and referenced variable names in repositories they authorize, without
any value leaving the scanner, and with coverage stated honestly.

## Requirements

### Requirement: Authorized scope only
Discovery SHALL scan only repositories named explicitly by the operator and SHALL NOT enumerate the filesystem or contact a provider.

#### Scenario: Name does not resolve to a repository root
- **WHEN** a named path is missing, is not an exact Git root, or is shallow or borrows objects from another store
- **THEN** report it as not scanned, without counts, and exit unsuccessfully

### Requirement: Findings never leave the scanner as values
The report SHALL contain only the operator's repository names, commit IDs, scanner identity, rule identifiers with counts, variable names and limitations; it SHALL NOT contain matched values, source lines, paths, authors or commit messages.

#### Scenario: Seeded leak in history
- **WHEN** a synthetic token was committed and later removed, or added only in a merge resolution or a side ref
- **THEN** the report counts it under its rule and the token appears nowhere in the output

#### Scenario: Repository tries to hide a leak
- **WHEN** the repository carries its own scanner configuration, ignore file, suppression comment or attributes marking the file binary
- **THEN** the leak is still counted

### Requirement: Failure is not a clean result
Discovery SHALL report a failed or partial scan as such and SHALL NOT present it as zero findings.

#### Scenario: Scanner cannot read history
- **WHEN** the scanner reports an error even though it exits successfully
- **THEN** the repository is `scan-error` with no counts

#### Scenario: Unreadable ref or leftover container
- **WHEN** a ref is malformed or points to a missing object, or the scanner container cannot be removed
- **THEN** the repository is not reported as scanned, and a leftover container is named to the operator

### Requirement: Variable names without values
Discovery SHALL list environment variable names referenced by tracked files at HEAD from recognized syntax only, with how each was referenced.

#### Scenario: Example environment file and workflow
- **WHEN** a tracked example file assigns a value and a workflow reads a repository secret
- **THEN** both names are listed and no assigned value appears

### Requirement: Declared coverage
Every report SHALL state what was not examined.

#### Scenario: Successful scan with no findings
- **WHEN** a scan succeeds and finds nothing
- **THEN** the report still states that this does not show the absence of secrets
