## Why
The owner's first real use took eight commands for each service, and one of them broke a CI runner.

## What Changes
- `cap-up.ps1`: one command that delivers to Compose services and always cleans up.
- The local real-secrets rule accepts a paused runner, not only a stopped one.

## Capabilities
### Modified Capabilities
- `cap-secret-delivery`: a whole delivery round in one step.
