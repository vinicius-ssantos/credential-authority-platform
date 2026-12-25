# Leases, revocation and the operation firewall (M5, M6, synthetic)

Verified in the lab against the provider emulator only; real GitHub is NOT_TESTED.

## Lifetimes

| Lifetime | Bound |
|---|---|
| Operation authorization | The workload assertion, at most 120 s, single use |
| Provider token | Revoked at the end of the operation; otherwise provider expiry, assumed one hour plus skew |
| Operation | One request; provider calls have transport timeouts |

No token is cached, shared or reused, so there is no cache to partition.

## Lease states

`requested` -> `failed` | `unknown` | `issued` | `revoked_confirmed` | `revocation_unconfirmed`;
`issued` -> `unknown` | `revoked_confirmed` | `revocation_unconfirmed`;
`unknown` | `revocation_unconfirmed` -> `expired_unconfirmed`. Every other transition is refused.

| `recovery leases` outcome | Meaning |
|---|---|
| `confirmed_revoked` | Acknowledged and a follow-up read was denied |
| `not_issued` | The provider rejected the request |
| `pending` | May still work until `not_after` |
| `unbounded` | The provider stated no usable expiry; only the owner can end it |
| `expired_by_time` | Past `not_after`. Inferred from the clock, never reported as revoked |
| `in_flight` | Operation not finished |

`recovery settle` moves only past-bound leases to `expired_unconfirmed`. A token value is never stored, so CAP
cannot revoke a lease after the operation ends.

## Rotation and emergency revocation

| Credential | State |
|---|---|
| Provider token | Rotation unsupported and unnecessary |
| Workload keys and certificates | Registry change (`lab/cap/registry.py`), applied on the next request |
| App signing key | Replacement and verification in `lab/cap/custody.py`; validating the new key against real GitHub before the switch is NOT_TESTED |
| Outstanding token in an emergency | Owner suspends the installation or deletes the App key in GitHub; CAP cannot confirm it |
| Local stop | `recovery contain <principal>` or a policy revocation, both immediate |

## Firewall

- Typed requests only: unknown fields, duplicate keys, refs, URLs, encoded or absolute paths are refused.
- The only operation is a read; there is no write, so protected refs cannot be changed through CAP.
- Destinations are fixed in configuration; redirects are not followed; provider replies above 1 MiB are refused.
- Per-certificate request limit per minute (`recovery rate <n>`, default 600), checked before state or audit work.
  It is in memory: a restart resets it, and it is not shared between replicas.
- Task budgets, single-use assertions and a hash-chained audit that fails closed.
