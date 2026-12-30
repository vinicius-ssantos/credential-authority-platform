# A way in for the agent

## Why
Declared actions exist, but an agent has no way to ask for one without a terminal on the host.

## What Changes
- `deploy/door.py`: MCP over HTTP with `list_actions` and `run_action`, behind a bearer token.

## Impact
Synthetic only. No rule or deployment changes.
