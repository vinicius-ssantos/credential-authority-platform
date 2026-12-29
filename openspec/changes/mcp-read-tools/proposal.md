# Offer the reads as MCP tools

## Why
The architecture gives agents typed operations over MCP. Today an agent needs a terminal.

## What Changes
- `deploy/mcp.py`: list issues, read an issue, read a file, under a task the owner granted.

## Impact
No new operation, permission or scope. It is an interface, not isolation.
