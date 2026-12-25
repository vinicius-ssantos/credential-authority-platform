## Context
One token per operation, never stored. State is a projection of the audit log.

## Goals / Non-Goals
Honest lease outcomes and bounded intake. Non-goals: token caching, write operations, egress firewalling,
a shared rate limiter.

## Decisions
The bound is assumed before issuance and only lengthened by a later provider expiry. Settlement is by clock
and is named `expired_unconfirmed`, not revoked. The limiter runs before audit work and records one refusal
per window.

## Threat model and trust boundaries
A workload may flood, smuggle payloads or replay. A provider may redirect, inflate or omit. The clock is
trusted; clock failure is NOT_TESTED.

## Risks / Trade-offs
An in-memory limit resets on restart.

## Migration Plan and rollback
New state only; revert the commit.

## Open Questions
None for the synthetic stage.
