# M2-02 - Protected custody and signer (design draft)

Issue #8. BLOCKED on M1-02 (#6). M0 candidate OpenBao 2.7.2 pinned digest and 13/13 dev smoke are historical evidence only. Non-dev lab, TLS, seal/recovery and provider key import remain unqualified. No infrastructure, credentials or privileges created here.

## Roles and allowed operations
| Identity | Allowed design scope | Forbidden |
|---|---|---|
| Independent bootstrap/recovery | Explicit initial setup, seal/unseal and recovery under separate authorization | Routine CAP operation or agent-visible key/share |
| Vault admin | Versioned policy and lifecycle maintenance in qualified boundary | Self-authorizing issuer or untrusted runner use |
| Issuer | Typed authorized signing request to exact issuer/environment key and internal provider exchange | Key export, generic signing, arbitrary endpoint, policy or root access |
| Executor | Approved typed operation using short-lived protected credential | Signer admin, credential passthrough, arbitrary target |
| CAP metadata service | Non-secret references, versions, fingerprints, lease and outcome metadata | Key bytes, tokens, unseal material, secret response payload |
| Runner / agent | Metadata and typed authorized operation results | Vault access, signing API, administrative or recovery credential |

Different identities alone are insufficient on a shared privileged host. Independently control transport, deployment, storage and policies; isolate signer and issuer from untrusted runtimes. Treat non-exportability as a scoped policy/engine property to test, not proof of HSM or host-admin resistance. No universal root token in normal operation.

## Bootstrap and recovery plan (not executed)
After #6 and explicit lab scope approval, verify pinned artifact/provenance and version security; create disposable isolated non-dev custody with validated TLS and persistent test storage. Establish independent seal/recovery custody outside CAP. Remove bootstrap access from routine roles and verify negative access. Select storage and seal with tested recovery dependencies; integrated storage is a candidate, not a deployed choice. Protect snapshots and configuration separately; encrypted storage snapshots do not make configuration or recovery material safe to disclose. Restore only into quarantine, reconcile independent key/grant/policy evidence and verify deny behavior before enabling operations. Compromised issuer keys must be independently invalidated at provider, replaced, and never restored into active custody. Separate outstanding grant revocation from key invalidation. #9 owns independent incident drills and measured recovery; M4 owns GitHub-compatible protected import and provider issuance evidence. No claim that local key generation proves imported RSA interoperability.

## Future test matrix (all NOT RUN)
| ID | Expected evidence |
|---|---|
| VAULT-01 | Pinned non-dev isolated synthetic lab with verified TLS, no unintended network or host access |
| VAULT-02 | Independent bootstrap/recovery, no root token in routine operation |
| VAULT-03 | Scoped signer positive control and rejection of cross-key/environment, unauthorized purpose and algorithm |
| VAULT-04 | Export, key-policy mutation and arbitrary signing denied to workload/issuer |
| VAULT-05 | Metadata, logs, artifacts and agent output contain no synthetic secret canary |
| VAULT-06 | Seal, restart and unseal behavior verified under independent recovery custody |
| VAULT-07 | Backup integrity and isolated restore observed; quarantine rejects stale key/grant state |
| VAULT-08 | Outage or uncertain recovery denies affected use; no plaintext fallback |
| VAULT-09 | Cleanup verified; no residual lab credentials or resources |
| VAULT-10 | M4 handoff identifies protected import and signature compatibility as unverified until actual provider test |

Sources: OpenBao storage https://openbao.org/docs/concepts/storage/ ; seal https://openbao.org/docs/concepts/seal/ ; integrated storage https://openbao.org/docs/concepts/integrated-storage/ . Verify pinned-version behavior before implementation. M0 evidence: docs/discovery/credential-backends.md.

## Synthetic implementation (stage 1)

Run by `python3 -B lab/run.py`; see `lab/README.md`. One operator and one Docker daemon: no independence.

| ID | Lab result |
|---|---|
| VAULT-01 | Pinned non-dev node, TLS verified only with its one-run CA, internal networks. Image provenance beyond the digest is not verified. |
| VAULT-02 | Root token revoked after enrollment and shown unusable. Independent recovery custody: NOT_TESTED. |
| VAULT-03 | Lab signer succeeds; other environment's key, other hash, PSS, omitted algorithm, prehashed and batch input are not allowed. Signing purpose is enforced by broker code only. |
| VAULT-04 | Export, key read, policy change, token creation and snapshot denied to the signer. |
| VAULT-05 | Signer token, backup token, unseal share and issued tokens absent from logs, audit, state and outputs. |
| VAULT-06 | Sealed and stopped custody deny; unseal resumes. |
| VAULT-07 | Snapshot restored into an isolated node with the original share; key matches; truncated snapshot refused. Reconciling revocations made after the snapshot: NOT_TESTED (#9). |
| VAULT-08 | Outage and seal deny, with no fallback. |
| VAULT-09 | Containers, volumes, networks and image removed. |
| VAULT-10 | RSA import is exercised by the sandbox rehearsal; real GitHub acceptance is NOT_TESTED (M4). |

## Integrated design evidence

PR #39 exact head 53eea37d7777f87708588f1cf710432c4506fd88 received [Codex code review without findings](https://github.com/vinicius-ssantos/credential-authority-platform/pull/39#issuecomment-7345737696) and [CI PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46883509920). Merge 8f2de7a1beaab3fb365597cf456782cfe75ec665 passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46885596744). Existing tests 23/23, strict OpenSpec 8/8. Design review only; all new operational test cases remain NOT RUN, and issue #6 remains a prerequisite.

## Stage 1 acceptance (2026-12-25)

Accepted at the owner's request for the synthetic lab only, against VAULT-01 to VAULT-10 as tabulated above. Code at
`332a6282311001029590053c35b2c41eb2945d40`: lab 158/158, CI PASS, automated review only (no independent or human review).

Residual risks: independent bootstrap and recovery custody is NOT demonstrated (one operator and host); single unseal share; backup on the same host; no custody audit device. Requirements that these leave unmet for real use remain binding for stage 3.
