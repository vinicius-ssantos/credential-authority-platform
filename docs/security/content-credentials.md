# Credentials for content work: future integration (ACP-G027, #43)

An evaluation, not an implementation: no account, secret, migration or provider call was made. Statements about a
provider come from a web search on 2026-12-28 of the pages linked, not from tests; check them again before building.

| Provider | What it issues | Short-lived option | How CAP would fit | Depends on |
| --- | --- | --- | --- | --- |
| Claude API | API key; [Workload Identity Federation](https://platform.claude.com/docs/en/manage-claude/workload-identity-federation) | Yes: an OIDC token is exchanged for a short-lived token | Federate the workload directly; CAP brokers no key | An OIDC issuer the provider accepts (CI already has one) |
| Higgsfield | [Key id and secret](https://docs.higgsfield.ai/docs/authentication) | None found; expiry and revocation not documented in what was found | CAP keeps the pair and calls typed operations; the agent never gets it | Secret custody for static values (#25); a provider answer on rotation |
| Meta | OAuth tokens; [system user tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens), 60 days or non-expiring; revocable | Partly: 60-day tokens with refresh | Broker holds the token, refreshes and revokes; typed operations only | OAuth enrollment by the owner (#25); app review for some permissions |
| Object storage (Cloudflare R2) | Access key pair; [temporary credentials](https://developers.cloudflare.com/r2/api/s3/temporary-credentials/) | Yes: scoped by bucket, prefix or object, with a lifetime | Issuer adapter like the GitHub one: issue per task, narrow scope | A parent token in custody (#24) |

## Rules any of these must keep

- The official issuer stays the issuer: CAP does not copy or replace a provider's own identity.
- Prefer federation or temporary credentials; keep a static secret only where the provider offers nothing else,
  and then expose operations, never the value.
- Not part of the MVP. Each provider is its own change, with synthetic tests first and the owner's enrollment.

## Order suggested

1. Claude by federation (no secret to keep). 2. R2 temporary credentials. 3. Meta. 4. Higgsfield, last: the least
is known about revoking it.
