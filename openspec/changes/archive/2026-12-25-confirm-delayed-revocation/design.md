## Context
Provider propagation delay is the presumed cause; the failing run did not record the status.

## Goals / Non-Goals
Confirm late revocations without ever confirming on anything but a denial. Non-goals: background re-checks,
storing the token.

## Decisions
At most five reads, waiting 0.25, 0.5, 1 and 2 s between them, all within 6 s; each read is capped to the time left. Only 401 confirms. Reads are idempotent.

## Threat model and trust boundaries
A provider that keeps accepting the token is reported unconfirmed. The extra reads use a token already held for
the same typed operation and return nothing to the caller. Diagnostics contain status codes only.

## Risks / Trade-offs
A slower answer when revocation does not apply. A delay beyond the window stays unconfirmed.

## Migration Plan and rollback
No data change; revert the commit.

## Open Questions
Actual propagation time at GitHub.
