## 1. Design
- [x] 1.1 Define protected role and signer boundaries.
- [x] 1.2 Define bootstrap, backup/unseal and negative test matrix.
- [x] 1.3 Independently review the draft and record commit-bound evidence (PR #39, exact head 53eea37d7777f87708588f1cf710432c4506fd88, no findings; post-merge CI 46885596744 PASS).
## 2. Implementation and acceptance (stage 1, synthetic)
- [x] 2.1 Stage 1 admission applies (synthetic, disposable); no other authorization used.
- [x] 2.2 Pin and verify artifact; establish isolated non-dev synthetic custody and signer.
- [x] 2.3 Execute role, export, metadata, logging, TLS and backup/unseal tests (VAULT table in the design document).
- [x] 2.4 Evidence and residual risks recorded in docs/security/protected-custody-design.md; accepted for stage 1 (synthetic) only, at the owner's request (#8).
