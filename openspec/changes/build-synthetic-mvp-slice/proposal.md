## Why
CAP has designs and fixtures but nothing that runs. The owner, its only operator, directed on
2026-12-25 that the smallest executable slice of the MVP path (M2 to M4) be built with synthetic data
in disposable containers, so design assumptions meet real processes.

## What Changes
- Add `lab/`: a broker, synthetic enrollment, an operator recovery tool, a GitHub App emulator and an
  OpenBao signing instance, run and torn down by one driver with positive and negative scenarios.
- Run that driver in CI as a separate job.

Scope: synthetic identities, keys and provider; local or hosted-CI containers only.
Non-goals: real credentials, a GitHub App, any external account, deployment, consumer changes, TLS,
independent admission or recovery, and acceptance of any milestone or issue.
Trust domains modeled (all under one operator): workload, broker, custody, provider, operator recovery.

## Capabilities
### New Capabilities
- `cap-synthetic-slice`: the disposable executable slice and the limits of its evidence.
### Modified Capabilities
None.

## Impact
New code under `lab/`, one unit test module, one CI job. No existing consumer is touched. Issues #6 to
#13 stay open.
