## Context
ADR reuse first: OpenBao already issues database logins. PostgreSQL enforces `VALID UNTIL` for new logins only, and does not end open sessions by itself.

## Goals / Non-Goals
Verify the grant contract. Not a CAP broker integration, not custody hardening, not a managed database.

## Decisions
- A non-superuser manager role with `CREATEROLE`, admin on the one reader role and `pg_signal_backend`.
- Temporary tables and connections are revoked from `PUBLIC`; each login is capped at two connections.
- Revocation disables login, terminates sessions, then drops the role.
- The issuer token may issue named roles and revoke only their leases.
- Custody runs in development mode in an internal network, with synthetic data.

## Risks / Trade-offs
If custody is unavailable, an open session outlives the expiry until custody returns. `pg_signal_backend` lets the manager end any non-superuser session. Renewal is granted per lease id, up to the role maximum.

## Migration Plan
None.

## Open Questions
How a CAP task names a database grant, and how a consumer receives a login without the agent seeing it.
