## Why

The GitHub tokens in the owner's `.env` files live for months. CAP already makes short GitHub App installation tokens,
but uses them itself and never returns them, so a program cannot have one.

## What Changes

A design only. A new operation hands a program an installation token that GitHub expires within one hour, limited to
the repositories and permissions of its task. It is an explicit exception to "the provider token never leaves the
broker" (`cap-synthetic-slice`), which stays for every other operation.

No code, rule or authority changes until the owner accepts this design.

## Capabilities

### New Capabilities

- `cap-short-token-delivery`: bounded delivery of short-lived GitHub App tokens to the owner's programs.

## Impact

Would change `lab/cap/`, `deploy/` and a security rule under `docs/security/`; the owner integrates each.
