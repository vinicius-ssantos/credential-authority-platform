## Why
Step 2 of the owner's aim (2026-12-29): one CAP on their VPS, their computer as a client.

## What Changes
- A second workload identity, exported once, for a client on another machine without Docker.
- A relay that publishes the broker on a private address only.

## Capabilities
### New Capabilities
- `cap-remote-client`: who may reach the instance from elsewhere, and how.
