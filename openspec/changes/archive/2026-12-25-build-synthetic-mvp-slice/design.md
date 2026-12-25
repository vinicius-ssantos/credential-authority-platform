## Context
`qualify-cap-governance` keeps privileged implementation NO_GO without independent admission, and
permits synthetic non-privileged validation. `docs/security/m2-qualification-handoff.md` also says not
to progress to M3 on design or fixture evidence.

This lab is treated as synthetic non-privileged validation: it holds no authority over any real
resource. That is an interpretation, recorded here rather than assumed. It goes further than the
earlier offline fixtures, on the owner's direction, and it changes no milestone status: nothing here
counts as progression of M2, M3 or M4.

## Goals / Non-Goals
Goals: exercise identity, policy, issuance, typed proxy, lifecycle, audit, containment and state
recovery across real process, network and custody boundaries.
Non-goals: see the proposal.

## Decisions
- OpenBao (M0 candidate, same digest) in non-dev mode provides the non-exportable signing key. The
  bootstrap root token is revoked and the broker holds an orphan sign-only token.
- Workload identity is an EdDSA assertion against an enrolled public key, bound to the request body,
  single use, at most 120 seconds. PyJWT and `cryptography` are hash pinned; no custom cryptography.
- Tasks and delegation live in a policy file the workload cannot write. Operations are a closed catalog.
- One provider token per operation: issue, verify scope, read, revoke, confirm. No token cache.
- The audit log is authoritative and SQLite is its projection. A projection behind or ahead of the
  log, or a log behind the operator checkpoint, quarantines the broker, which then writes nothing.
- Python, standard library HTTP. Lab choice only.

## Threat model and trust boundaries
| Threat (threat model ID) | Lab control | Not covered |
|---|---|---|
| T01 forged or replayed identity | Signature, audience, lifetime, body binding, atomic single use | Theft of a workload key; TLS |
| T02 confused deputy | Task bound to principal, project, environment, repository | Real project registry |
| T03 excess scope | Exact request and response comparison, then revoke | Real GitHub response shapes |
| T05 signer misuse | Sign-only token, no export | Payload restriction inside custody |
| T06 token leakage | Token stays in broker; outputs scanned | Broker memory, host administrator |
| T10, T11 ambiguous effects | `unknown` and `revocation_unconfirmed`, no retry | Reconciliation against a provider |
| T12 audit tampering | Hash chain, checkpoint, deny when unwritable | Independent retention and signature |
| T13 rollback | Quarantine and rebuild from the log | Restoring log and state together after the checkpoint |

Boundaries are containers, volumes and internal networks on one Docker daemon. Its administrator can
cross all of them.

## Risks / Trade-offs
A green lab can be read as qualification. The report and README list untested items, and no issue or
milestone is closed by it. The emulator may differ from GitHub; a live sandbox needs a separate,
owner-approved change.

## Migration Plan and rollback
No consumers. Rollback is reverting the merge; the driver removes its containers, volumes, networks
and image.

## Open Questions
Whether to create a sandbox GitHub App; transport security; where independent evidence lives for a
single operator; the product language.
