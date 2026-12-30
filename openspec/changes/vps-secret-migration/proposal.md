## Why
The owner wants the services already on the VPS, and the ones added later, to keep their secrets in CAP without
handling each value by hand (2026-12-30). The owner chose that an agent runs the migration.

## What Changes
- `deploy/migrate.py` copies the Secrets that workloads use into CAP and back into a `cap-NAME` Secret, checking
  that the copy is identical. `secret import-json` and a data key name in `deploy/k8s_secret.py` support it.
- Stage C of `docs/security/vps-real-secrets.md` and `AGENTS.md` allow an agent to run it. This changes an
  admission rule: only the owner integrates it.

## Capabilities
### Modified Capabilities
- `cap-secret-delivery`: migrating existing cluster Secrets.
