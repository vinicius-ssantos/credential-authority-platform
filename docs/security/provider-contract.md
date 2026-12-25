# GitHub App provider contract (M4-02, synthetic)

Semantics CAP relies on. Verified against the lab emulator only; real GitHub is NOT_TESTED (stage 2).
The broker is `lab/cap/broker.py`.

| Operation | Semantics | Retries |
|---|---|---|
| Issue | One token per operation, one repository, the catalogued permissions. A reply that omits, widens or garbles scope or lifetime is refused and the token revoked. | None: issuance is not idempotent. Transport or unexpected status is recorded `unknown`. |
| Reissue | A new operation issues a new token under fresh authorization. | None automatic. |
| Renew | Unsupported: an installation token cannot be extended. | - |
| Validate | Unsupported: there is no introspection; only use shows validity. | - |
| Revoke | `DELETE /installation/token` with the token itself, confirmed by a denied read. | Up to 3 attempts on transport or 5xx; the confirmation read is repeated within a 6 s budget while not denied; otherwise `revocation_unconfirmed`. |
| Rotate token | Unsupported and unnecessary: tokens are not reused. | - |
| Rotate App key | Manual, in provider settings, by the owner. CAP cannot do it through the API. | - |

A refused or unavailable provider or custody denies the operation. There is no personal access token or
other fallback credential anywhere in CAP. A token whose revocation is unconfirmed, or whose issuance is
`unknown`, can stay valid until the provider expires it (about one hour); only the owner can cut it short,
by deleting the App key or suspending the installation.
