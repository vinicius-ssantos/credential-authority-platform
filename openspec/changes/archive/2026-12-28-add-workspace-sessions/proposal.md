## Why
Issue #20: sessions bound to a verified task and workspace, with untrusted code isolated from signer and vault.

## What Changes
- A session proxy that holds identity and task for one workspace.
- A container lab that attacks the boundary, run in CI.
- Lab and deploy networks fall back to an explicit subnet when a host's address pools are used up.

## Capabilities
### New Capabilities
- `cap-workspace-sessions`: what a workspace can and cannot do.
