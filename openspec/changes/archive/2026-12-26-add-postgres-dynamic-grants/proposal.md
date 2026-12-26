## Why
M11-01 (#24). Database passwords are long-lived static secrets. Short-lived per-use logins need their grant, expiry and revocation behaviour verified before CAP relies on them.

## What Changes
Qualify the database engine of the existing custody (OpenBao) against a disposable PostgreSQL: least privilege, expiry, revocation, renewal bound, manager password rotation and a narrow issuer token.

## Capabilities
### New Capabilities
- `cap-postgres-grants`: contract for short-lived PostgreSQL logins.
### Modified Capabilities
None.

## Impact
One disposable lab and one CI step. No broker operation, no consumer and no real database. The Cloudflare part of #24 is not covered: it needs an account.
