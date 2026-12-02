## Context
M0 verified limited synthetic dev-mode behavior. M2 requires non-dev isolation and independently recoverable custody; M4 requires actual provider-compatible import/signing qualification.
## Goals / Non-Goals
Specify minimal privilege, key/reference separation, protected signer usage, bootstrap and recovery plan. Do not create a second vault, custom crypto or reusable root credential.
## Decisions
Carry OpenBao forward for a later isolated non-dev lab, pin artifact and verify provenance/version security before execution. Separate recovery/bootstrap, vault administration, issuer, executor, metadata and runner identities. Use a typed signing boundary with issuer-specific approved key and algorithm, bounded payload and verified context; never expose an arbitrary signing oracle to agents. Constrain vault roles by exact path and operation, separate keys per issuer/environment and deny export and policy mutation. Use protected backup plus independently controlled seal/recovery material, quarantine restores and reconcile revocation and key status before use. See docs/security/protected-custody-design.md.
## Risks / Trade-offs
Shared host privilege, root/bootstrap exposure, seal dependency, sensitive backup configuration, signer misuse, key import incompatibility and provider-side revocation limitations. Remain NO_GO on unverified isolation or recovery.
## Migration Plan
After #6, qualify disposable non-dev synthetic lab, then M2-03 independent restore/incident exercise and M4 provider-specific signing. No live enrollment until scoped authorization.
## Open Questions
Select seal/storage topology and independent recovery identities; confirm supported protected import for pinned version and provider interoperability. Do not assume HSM guarantees from a non-exportable vault policy.
