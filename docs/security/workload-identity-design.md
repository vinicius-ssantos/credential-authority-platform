# M2-01 - Workload identity and registry (design draft)

Issue #7. BLOCKED on M1-02 (#6) for implementation and acceptance. No identities, credentials, registry entries, services or deployments created.

## Trust model and registry
Independent enrollment authority approves immutable CAP principal/project/environment IDs, identity profile, exact issuer/subject or certificate SAN binding, expected audience, role, status, version and revocation state. Display names and mutable repository names are not trust keys. Store only public trust material references, fingerprints and non-secret metadata; disable by default. Reject ambiguous bindings. Enrollment, update and disable require independently authorized operation and audit. A developer or workload may request enrollment but cannot activate its own trust binding.

| Boundary | Required decision |
|---|---|
| mTLS endpoint | Validate trusted chain, certificate validity, configured identity mapping and revocation policy at trusted terminator; never trust arbitrary forwarded certificate headers |
| JWT workload assertion | Validate signature using approved issuer key set, fixed allowed algorithms, expected token kind/audience, issuer/subject, exp and nbf when applicable, bounded issuance age; no arbitrary key URL or algorithm chosen by input |
| Sender constraint | If required by profile, verify actual certificate binding; TLS alone does not bind a bearer token to its sender |
| Replay | Separate reusable access tokens from single-use assertions; require a stable assertion ID and atomically consume it in a shared durable store scoped to issuer/profile, retain through accepted validity plus configured skew |
| Authorization | Verified principal is not a grant; verify task, delegation, project/environment, policy and resource independently at operation time |
| Administration | Separate admin identity profile, audience and policy; no workload-to-admin conversion or implicit Gateway identity elevation |

Unknown issuer/key, stale registry, unresolved revocation, lost replay state or unreliable clock denies affected use. During key rotation, accept only keys within independently controlled validity policy; do not extend token validity to recover availability. Do not fetch arbitrary issuer/JWKS URLs supplied by the assertion. Candidate library, clock tolerance and revocation semantics must be pinned and tested after #6.

## Future test matrix (all NOT RUN)
| ID | Expected evidence |
|---|---|
| ID-01 | Valid isolated workload profile authenticates only its registered scope; no implicit operation grant |
| ID-02 | Invalid signature, issuer, audience, algorithm, token kind, unknown key or expiration rejected |
| ID-03 | Untrusted certificate, forged forwarded header, wrong SAN and sender-binding mismatch rejected |
| ID-04 | Cross-project/environment, ambiguous/disabled binding and unregistered principal rejected |
| ID-05 | Workload admin access and self-enrollment mutation denied |
| ID-06 | Concurrent single-use assertion replay: at most one consumption; restart retains replay state |
| ID-07 | Registry, verifier, replay-store or clock failure denies affected operations |
| ID-08 | Key rotation and enrollment disable invalidate affected use within specified bounds |
| ID-09 | Authenticated identity without trusted task/delegation or policy denied before provider call |
| ID-10 | No raw identity credential or sensitive claims in logs/metadata/agent outputs |

References: RFC 8725 https://www.rfc-editor.org/rfc/rfc8725.html ; RFC 8705 https://www.rfc-editor.org/rfc/rfc8705.html ; RFC 9700 https://www.rfc-editor.org/rfc/rfc9700.html . These guide validation and sender constraint, not a claim of protocol conformance. Review exact issuer-specific profiles before implementation.

## Integrated design evidence

PR #39 exact head 53eea37d7777f87708588f1cf710432c4506fd88 received [Codex code review without findings](https://github.com/vinicius-ssantos/credential-authority-platform/pull/39#issuecomment-7345737696) and [CI PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46883509920). Merge 8f2de7a1beaab3fb365597cf456782cfe75ec665 passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46885596744). Existing tests 23/23, strict OpenSpec 8/8. Design review only; all new operational test cases remain NOT RUN, and issue #6 remains a prerequisite.

## Offline replay storage experiment

The test-only module tests/test_replay_fixture.py uses a disposable local SQLite table with a composite unique key (issuer, profile, assertion ID). Eight simultaneous independent connections attempt the same fixed tuple; one committed insertion and seven duplicate outcomes are expected. A fresh Python process checks duplicate detection after commit. Separate fictional issuer/profile tuples are checked, as are missing, corrupt and exclusively locked storage. The fixture emits only FIXTURE_RECORDED_ONLY, FIXTURE_DUPLICATE or FIXTURE_UNAVAILABLE; none is a grant or an authentication result. It has no credentials, network, identity provider, trusted time or live registry. This is an atomicity/durability primitive experiment, not operational ID-06/ID-07 qualification or a choice of SQLite for CAP production. Profile binding, globally consistent replay scope, expiry retention, failover, rollback resistance and the PostgreSQL candidate require independent implementation and tests after #6.

## Synthetic implementation (2026-12-25)

Implemented in `lab/` (#7) under admission stage 1: #6 is accepted and the owner asked to continue
implementation. The status lines above describe the design draft. Identity profile: mTLS with a
throwaway lab CA, plus a single-use EdDSA assertion bound to the client certificate (x5t#S256) and
to the request body. The registry is versioned, re-read per request, changed only with a separate
administrator key and audience, and refused if it moves backwards.

| ID | Lab result | Limit |
|---|---|---|
| ID-01, ID-02 | Covered | Static keys; no issuer federation or JWKS |
| ID-03 | Covered: untrusted CA, no certificate, wrong SAN, binding mismatch, forged header | No certificate revocation or rotation |
| ID-04 | Cross-project, cross-environment, disabled and unregistered covered | Ambiguous binding is refused by code, not drilled live |
| ID-05 | Covered | Same operator holds workload and administrator keys |
| ID-06 | Concurrent replay and restart covered | One broker; no distributed replay store |
| ID-07 | Registry corrupt and rollback, audit and state failure covered | Clock failure NOT RUN |
| ID-08 | Rotation overlap, retirement and disable covered | Overlap expiry by elapsed time NOT RUN |
| ID-09, ID-10 | Covered | Output scan covers tokens and keys, not every claim |

## Stage 1 acceptance (2026-12-25)

Accepted at the owner's request for the synthetic lab only, against ID-01 to ID-10 as tabulated above. Code at
`332a6282311001029590053c35b2c41eb2945d40`: lab 158/158, CI PASS, automated review only (no independent or human review).

Residual risks: no OIDC/JWKS, clock failure or certificate revocation; one broker replay store; one operator holds workload and administrator keys. Requirements that these leave unmet for real use remain binding for stage 3.
