## Context
Issue #2 requires redacted inventory and coverage. Static references are not proof of active credentials or permissions.

## Goals / Non-Goals
Aggregate fixed-marker file counts for the explicitly scoped repositories, identify unknowns, and test redaction. Do not inspect live secret stores, untracked configuration, Git history or provider permissions.

## Decisions
Use Git grep list-only with fixed strings against immutable HEAD from a fresh bare repository with read-only object-store alternates and isolated Git configuration, suppress stderr and never export matched text, paths or values. Exclude common secret paths and binary files. Count matches per category; categories may overlap. Use standard-library Python and synthetic repositories for tests. Record unavailable/error separately from zero.

## Risks / Trade-offs
False positives in docs/tests, missed aliases, local HEAD differs from remote, no scope/usage inference. Keep provider and runtime state unknown. M10 adds qualified discovery after MVP.

## Migration Plan
No migration or external writes beyond CAP PR. Review the aggregate inventory and extend only with independently scoped discovery.

## Open Questions
Provider-specific permission metadata, non-Git references, deployment bindings and actual credential validity remain unknown.
