## Why

The owner lost the unseal share of the `vps` instance. Its data and backups cannot be read. The values in use are in
the `cap-*` Secrets; `migrate.py run` would read the originals, which hold older values.

## What Changes

- `vps-owner.ps1 -Recover`: a new instance that takes its values from the `cap-*` Secrets; no value is typed.
- Before the VPS copy of a new share is deleted, the owner gives it back from the password manager and it must match.

## Capabilities

### New Capabilities

- `cap-vps-recovery`: rebuilding the VPS instance after a lost share.

## Impact

`deploy/` and `docs/security/vps-real-secrets.md`: the owner integrates and runs it. No agent runs it.
