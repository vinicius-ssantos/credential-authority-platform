## Why

A new project keeps its secrets in `.env` unless the owner remembers to move them.

## What Changes

Two owner tools: one moves a project's secrets into CAP, one warns about secrets left in environment files. They do
not and cannot force a program on the owner's computer through CAP.

## Capabilities

### New Capabilities

- `cap-project-onboarding`: moving a project into CAP and noticing what stayed outside.

## Impact

`deploy/`; the owner integrates it. Use is bounded by `docs/security/local-real-secrets.md`.
