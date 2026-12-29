## Why
Issue #24 asks for supported token rotation qualified in a sandbox. Nothing had called Cloudflare.

## What Changes
- A standalone qualification of account API token rotation and removal against an empty test account.
- A scoped exception in AGENTS.md for that account's expiring token.

## Capabilities
### New Capabilities
- `cloudflare-rotation`: what rotation and removal of an account token do.
