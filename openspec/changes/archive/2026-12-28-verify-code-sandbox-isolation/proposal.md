## Why
Issue #20 stays open until the isolation is tested with the server that runs untrusted code (owner, 2026-12-28).

## What Changes
- A lab that runs mcp-code-sandbox's tool layer beside a CAP lab and attacks from inside a sandbox container.
- The declared role of the two MCP servers. No rule of either changes.

## Capabilities
### Modified Capabilities
- `cap-workspace-sessions`: untrusted code gets data, never a session.
