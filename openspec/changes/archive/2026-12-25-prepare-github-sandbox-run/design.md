## Context
Stage 2 requires owner approval to create the App and revocation from provider settings without CAP.
`github-sandbox-plan` defines test IDs GH-01 to GH-13 and forbids plaintext custody fallback.

## Goals / Non-Goals
Goals: protected key import, explicit scope, typed result, negative probes, redacted report.
Non-goals: see the proposal.

## Decisions
- The owner may ask an agent to start a sandbox run (owner decision, 2026-12-25). Sandbox only.
- One-shot run: the lab, custody and imported key exist only for the duration of the command.
- The PEM travels over stdin to the enrollment container, is wrapped for OpenBao transit import
  (RSA-OAEP and AES-KWP from `cryptography`) and is never written to a volume by this code.
- The public key read back from custody must match the supplied key.
- Negative probes use a token issued inside a one-shot container that prints only booleans.

## Threat model and trust boundaries
| Threat | Control | Not covered |
|---|---|---|
| Key disclosure | Stdin only, non-exportable custody, output scan, no CI; an agent only on the owner's request | Owner machine, host administrator, container memory, the downloaded PEM; an agent with file access to that machine is stopped by conduct, not by a technical control |
| Excess scope | App granted contents read only; explicit repository and permission; response verified | App configured with more by mistake: write probe detects only contents write |
| Credential in provider response | Typed result fields only | Sensitive data inside file content |
| Token outlives the run | Revoke and confirm per operation | Unknown outcomes expire at the provider within an hour |
| Traffic interception | Broker uses HTTPS to a fixed host and refuses redirects | No egress allowlist |

## Risks / Trade-offs
The live path (GitHub behavior, container egress and TLS) is untested until the owner runs it.

## Migration Plan and rollback
No consumers. The owner deletes the App key to revoke; reverting the merge removes the code.

## Open Questions
Whether GitHub confirms revocation immediately enough for the single follow-up read.
