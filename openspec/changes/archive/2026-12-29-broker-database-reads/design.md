## Decisions
- The broker runs the query and keeps the login (typed proxy, as for GitHub), over handing a login to the
  application. The owner left the choice to the agent ("as you think best") on 2026-12-29.
- Tasks gain an optional `databases` list; existing tasks stay valid and no state schema changes.
- A separate custody policy, attached only when a database is enrolled.
- Revocation is confirmed by the database refusing the login, not by custody's answer alone.

## Risks
- A new driver (pg8000 and its dependencies) is in the broker image, which the pilot also builds.
- With custody down, a login already issued stays valid until its deadline; the broker closes its own session.
