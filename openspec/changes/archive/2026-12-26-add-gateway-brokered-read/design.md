## Context
The broker already authorizes by workload identity and task. The gateway is one workload serving many callers.

## Goals / Non-Goals
One read operation end to end. Not delegated caller identity, not replacing existing GitHub tools, not real use.

## Decisions
- The gateway authenticates as one enrolled workload and maps each authenticated caller to a task.
- The broker alone decides repositories and operations; no cache, no retry.

## Risks / Trade-offs
A compromised gateway can use every task mapped to it. The broker audit separates callers only by task.

## Migration Plan
Off by default; removing the allowlist entry disables it.

## Open Questions
Delegated caller identity; issue and rotation of the gateway workload key.
