## Why
The security review of 2026-12-31 found that an agent can integrate code under `deploy/` that later runs on the
VPS with real values and the unseal share.

## What Changes
Only the owner integrates a change under `deploy/` or `lab/cap/`.
