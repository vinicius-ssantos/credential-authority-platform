# Let the owner's pilot read issues

## Why
The broker reads issues, but the pilot's scope forbids the permission, so it cannot be used on a real repository.

## What Changes
- The pilot accepts an App with read-only `issues` besides `contents` and `metadata`.
- `docs/security/pilot-real-use.md` records the permission and the risk of untrusted issue text.

## Impact
Takes effect only if the owner integrates it. The end date, the repository limit and who holds the key are
unchanged. Using it means recreating the pilot, with a new App key.
