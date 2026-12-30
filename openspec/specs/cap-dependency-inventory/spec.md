# cap-dependency-inventory Specification

## Purpose
List what the repository depends on, scan it for known vulnerabilities and keep the findings' triage as evidence.

## Requirements

### Requirement: Inventory of pinned dependencies
The inventory tool SHALL list the packages of every pinned image and lockfile, report known advisories and state what it does not cover.

#### Scenario: Scan completes
- **WHEN** the tool runs with Docker and OSV available
- **THEN** it writes a CycloneDX document and the findings, and names what was not inventoried

#### Scenario: Incomplete answer
- **WHEN** OSV returns fewer results than queries or a paged result
- **THEN** the tool fails instead of reporting a partial result
