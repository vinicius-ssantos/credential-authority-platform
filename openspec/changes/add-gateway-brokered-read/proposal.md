## Why
#18. The gateway forwards one static GitHub token. A first tool should read through CAP instead, so callers get only what their delegated task allows.

## What Changes
central-mcp-gateway gains `github.read_file_brokered` (off by default, its ADR 0024). This repository gains a lab script that runs a gateway image against the real lab broker, and the provider emulator can have more than one installed repository.

## Capabilities
### New Capabilities
- `cap-gateway-read`: what a gateway caller may read through CAP.
### Modified Capabilities
None.

## Impact
No broker change. No deployment. The lab script is run by hand: the gateway is another repository.
