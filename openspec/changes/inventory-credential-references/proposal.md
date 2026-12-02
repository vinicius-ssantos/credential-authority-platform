## Why
M0-01 needs a repeatable, read-only inventory of known credential references without exporting secret values.

## What Changes
- Scan explicit consumer repositories at immutable local Git commits using fixed marker names.
- Publish aggregate counts, coverage, limitations and synthetic fixture tests.
- No runtime credential collection, provider introspection, rotation, history scan or consumer mutations.

## Capabilities
### New Capabilities
- `credential-inventory`: redacted, commit-bound reference inventory.
### Modified Capabilities
None.

## Impact
CAP discovery tooling and documentation only; depends on bootstrap PR #1.
