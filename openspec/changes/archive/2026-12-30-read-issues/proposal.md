# Read issues through the broker

## Why
An agent's everyday GitHub reading is issues, and CAP can only read repository metadata and files. Without this,
the agent keeps using a stored token for the rest.

## What Changes
- Two read operations, `repo.list_issues` and `repo.read_issue`, with `issues: read` and `metadata: read`.
- `cap grant --issues` and `cap read --issues | --issue N`.

## Impact
Synthetic only. The owner's pilot keeps refusing issues: using them against real GitHub needs `issues: read` on
the App and a change to `docs/security/pilot-real-use.md`, which only the owner decides.
