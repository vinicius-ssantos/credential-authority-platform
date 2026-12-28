## Why
Issue #21: CI jobs need access without root keys on runners, and untrusted workflows must be refused.

## What Changes
- A job gate: a session opened only by a matching GitHub Actions OIDC token.
- A container lab with a synthetic issuer and a compromise drill, run in CI.
- Runner evaluation and native-identity guidance.

## Capabilities
### New Capabilities
- `cap-ci-job-identity`: which job may use which task.
