# A consumer can verify a workload identity

## Why
A consumer that keeps its own authorization needs to know who a workload is. Today every operation reads or delivers
something and spends the task's budget, so each check does too (issue #145).

## What Changes
- `identity.verify`: a task may list it. The answer is the principal, a correlation id and the task's expiry.
- It records its own `verified` audit event: the assertion is consumed and no budget counts it.

## Impact
Synthetic lab only. No policy, deployment or persistent instance changes. A persistent instance gets the broker code
only when the owner runs `cap.py upgrade`. The owner integrates the change.

The audit log is read whole on every request and is not rotated, so frequent verification makes every request slower.
This change does not measure or bound that.
