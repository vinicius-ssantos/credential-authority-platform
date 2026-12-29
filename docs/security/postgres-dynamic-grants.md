# Short-lived PostgreSQL logins (M11-01)

`python3 -B lab/postgres.py` runs PostgreSQL 17 and OpenBao's database engine in a disposable internal
network and checks the contract below. Synthetic data only.

| Behaviour | Result |
|---|---|
| Distinct login per issuance, read of one table, two connections at most | PASS |
| Writes, schema, roles, temporary tables, `postgres` and `template1` databases, `SET ROLE` of the manager | refused |
| Revocation | open sessions ended, login refused, role removed |
| Database unreachable during revocation | reported as failure; retry succeeds |
| Expiry | login refused and session ended |
| Transport | TLS required; an unverified server is refused by the client and by custody |
| Manager password rotation | old password refused; issuance and revocation still work |
| Issuer token | cannot read configuration, change roles, rotate, or revoke other roles' grants |

## Reads through the broker

`python3 -B lab/database_broker.py` puts the same grants behind CAP: workload identity, a task that names both the
operation and the database, and the hash-chained audit. A caller asks for a named query (`db.list_items` on `app`)
and gets rows. The broker asks custody for a login, uses it over verified TLS, revokes it and records
`revoked_confirmed` only when the database then refuses that login; if removal fails it records
`revocation_unconfirmed`. **The login never reaches the caller**, so this does not give an application a connection
string: handing logins out would be a different decision.

The query is fixed in code over a synthetic table. The custody manager password is rotated at enrollment, and the
broker's token may only issue from the `reader` role and revoke those leases. NOT_TESTED: registering queries or
databases without changing code, parameters, result size limits beyond the query's own, concurrent load, the
persistent instance (`deploy/cap.py` has no database), custody restart or restore with this engine.

## Limits to decide on before use

- If custody is down when a login expires, an **open session stays alive** until custody returns. New logins
  are still refused, because the database enforces `VALID UNTIL`.
- The database deadline is a few seconds (about 5 here) after the lease ends; plan TTLs with that margin.
- A database created later grants `CONNECT` to everyone by default; it must be revoked when it is created.
- The manager role holds `pg_signal_backend`, so it can end any non-superuser session.

NOT_TESTED in `lab/postgres.py`: TLS to
custody, certificate rotation,
custody hardening for this engine, managed services, replicas, poolers, other versions, row level security.
