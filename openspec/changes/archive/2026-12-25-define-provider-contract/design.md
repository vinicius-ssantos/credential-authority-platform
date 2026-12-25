## Context
Issuance is not idempotent; token revocation is.

## Goals / Non-Goals
Honest outcomes under provider faults. Non-goals: renewal, token caching, live provider calls.

## Decisions
Never retry issuance. Retry revocation three times with short backoff on transport or 5xx.

## Threat model and trust boundaries
The provider reply is untrusted input. A token with unknown or unconfirmed state may live until expiry.

## Risks / Trade-offs
Retries add under one second of delay to a failing operation.

## Migration Plan and rollback
No data migration; revert the commit.

## Open Questions
Real GitHub behaviour (stage 2).
