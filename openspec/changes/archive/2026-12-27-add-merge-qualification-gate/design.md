## Context
Sole operator. Independent qualification needs a second party that does not exist.

## Goals / Non-Goals
Bind evidence to the exact commit and reject mutated, stale or missing evidence. Not: independence, GitHub enforcement, judging test quality.

## Decisions
- Ed25519 through `openssl`; the statement is labelled `automated`.
- The check command and image come from operator configuration, never from the candidate.
- The check runs in a container without network, key or host files, on a tar built from the commit's objects.
- Fast-forward only, so the admitted commit is the checked one; git compares and swaps from the signed base.
- Evidence lives at most one hour. The evidence directory need not be trusted.

## Risks / Trade-offs
The candidate's own tests decide, so weakened tests pass. Whoever can write the hook, configuration or key, or the repository's files, bypasses the gate.

## Migration Plan
None. Rollback of a bad change is a forward revert commit, qualified like any other. Removing the gate means removing the hook.

## Open Questions
Whether the owner changes the independence criterion of #19 or a second qualifying party is provided.
