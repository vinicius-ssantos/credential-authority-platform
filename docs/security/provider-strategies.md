# AWS, OpenAI, OAuth and Telegram strategies (M11-02, #25)

A plan, not an implementation: no account, secret or provider call was made. Statements come from web searches on
2026-12-30 of the linked pages; check them again before building. Everything below is NOT_TESTED.

| Provider | Prefer | Static exception | Ending access |
| --- | --- | --- | --- |
| AWS | Federation: an OIDC token exchanged for role credentials, 900 s or more | None wanted; no IAM user keys | A single STS credential cannot be withdrawn; deny by `aws:TokenIssueTime` cuts every earlier session of the role ([docs](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)) |
| OpenAI | [Workload identity federation](https://developers.openai.com/api/docs/guides/workload-identity-federation) to a project service account | A project key in CAP custody where no accepted issuer exists | Delete the key; deleting a key does not delete its [service account](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/projects/subresources/service_accounts/methods/delete) |
| OAuth 2.0 | Short access tokens, narrow scope and audience; refresh tokens rotated or sender-constrained ([RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)) | The refresh token in CAP custody, never given to a caller | Revocation endpoint (RFC 7009) where the provider has one; otherwise the access token lives until it expires |
| Telegram bot | No federation or short-lived token found | The bot token in CAP custody | The owner replaces it in @BotFather ([docs](https://core.telegram.org/bots/features)); CAP then stores the new one |

## Rules

- Federate where the workload already has an identity; CAP then keeps no secret for that provider.
- A static value is delivered or used by CAP, with expiry and rotation recorded; it is never returned to an agent.
- No browser or UI automation: enrollment and BotFather steps are the owner's.
- Each provider is its own change: synthetic tests first, then the owner's sandbox account and a rule change for it.

## Order suggested

1. Telegram: assisted rotation needs only what CAP has (`-Set`, delivery); `jobHunterAgent` refers to it.
2. OpenAI or Claude by federation, when a workload with an accepted issuer calls them.
3. OAuth, per provider a project actually uses.
4. AWS, only if a project needs it; the inventory's "Cloud" marker does not show which cloud.

## What #25 still needs

Its acceptance asks to test enrollment, expiry and revocation on supported endpoints. That needs a test account or
bot per provider, chosen and created by the owner.
