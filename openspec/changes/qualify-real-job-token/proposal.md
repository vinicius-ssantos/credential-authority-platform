## Why
Issue #21: the job gate was only ever shown tokens made by the lab. Its claim names and signature check were not
tested against GitHub.

## What Changes
- A CI job with `id-token: write` presents its own real token to the gate; the provider stays synthetic.
- A second, narrow exception to synthetic-only credentials in `AGENTS.md`, decided by the owner on 2026-12-28.

## Capabilities
### Modified Capabilities
- `cap-ci-job-identity`: qualification with real platform tokens.
