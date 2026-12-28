## Why
Issue #24 lists TLS to PostgreSQL as not tested.

## What Changes
- The lab database admits only TLS; client and custody verify the server.

## Capabilities
### Modified Capabilities
- `cap-postgres-grants`: transport.
