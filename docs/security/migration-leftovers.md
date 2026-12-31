# What the VPS migration left behind

Checked on 2026-12-31 with `migrate.py plan` (names only). Every item below is the owner's: no agent changes or
deletes an original Secret or rotates a value (`vps-real-secrets.md`, stage C).

## Workloads that still read an original Secret

| Secret | Why it stays | To move it |
|---|---|---|
| `engineering/ao-grant` | an acceptance script writes a new one on each run | only if that script stops being used |
| `knowledge/ke-grants` | the ingest script rewrites it | the script would have to store the grants in CAP |
| `mcp/m8-gateway-canary-secrets` | the gateway's Redis reads it; Redis has no persistence and a restart drops the OAuth state | integrate and apply personal-platform-infra#502 when signing in again is acceptable |

## Original Secrets that nothing reads

The other migrated originals still hold the old values. They are the way back without CAP. Remove them only after a
current backup of CAP exists and the services have run on the copies for as long as the owner wants.

## Provisioning scripts

They create an original only when it is missing, which is the path for a new installation; `migrate.py run` copies
it afterwards. No change is needed. A later change of value goes through `vps-owner.ps1 -Rotate`.

## Values that passed through files outside CAP

Change them where they were issued, then, for a migrated one, `-Rotate`:

- the Cloudflare token found in local `.env` files: revoke it in the Cloudflare dashboard (My Profile, API Tokens);
- other credentials that exist in `.env` files on the PC, as each project moves to CAP.
