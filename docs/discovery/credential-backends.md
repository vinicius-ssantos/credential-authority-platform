# M0-02 - Credential backend evaluation

Status: M0-02 discovery selection accepted; production qualification remains pending. Issue #3. Date: 2026-11-27.

## Candidate comparison

| Candidate | Version / reference | License / edition | Runtime dependencies | Evidence |
|---|---|---|---|---|
| OpenBao | 2.7.2, digest pinned below | MPL-2.0; tagged LICENSE verified | One dev container for smoke; production storage, TLS, unseal, backup and monitoring required | 13/13 smoke checks passed |
| Infisical | v0.166.7 tagged source | MIT core; ee directories separately licensed; entitlements must be verified | Application, PostgreSQL, Redis in tagged production compose | Documentary only; runtime not tested |
| GitHub App | REST API 2026-03-10 documentation | Provider-native service, account/repository constraints | App registration, installation, protected signing key | Documentary only; sandbox in M0-03/M4 |
| GitHub Actions token / OIDC | Official service documentation, accessed 2026-11-27 | Provider-native, trust and account constraints | Workflow/job identity and relying provider trust | Documentary only; CI qualification M9 |

## Capability matrix

| Capability | OpenBao | Infisical | Native GitHub |
|---|---|---|---|
| Scoped secret read / deny writes | PASS | Documented; untested | Not a general-purpose vault |
| Short-lived credential / explicit revocation | PASS for Bao token | Documented; edition/runtime unverified | App installation token, one hour; provider test pending |
| Non-exportable RSA signing | PASS generated fixture key | Capability/edition not established | App signs JWT with separately protected key |
| Cross-path deny / signer isolation | PASS within single dev instance | Untested | Resource and permissions restriction documented |
| Imported GitHub RSA key and RS256 JWT | Untested | Untested | M4 sandbox required |
| Dynamic database lease, expiry and rotation | Untested | Documented; edition/runtime unverified | Not applicable |
| Production TLS, backup/restore, HA | Untested | Untested | Provider service; local trust/recovery remains |
| Workload federation | Documented; not exercised | Untested | GitHub Actions OIDC documented; live test pending |
| Operator burden | Single lab service; production complexity unmeasured | Three services in tagged compose; actual operating effort unmeasured | Less local secret custody where applicable; enrollment/policies remain |

## Executed experiment

Official image: ghcr.io/openbao/openbao:2.7.2
Immutable digest: ghcr.io/openbao/openbao@sha256:5046911075e137e154ce49ab051502f4ec7cf367d484ae4a4dce665d9b90561f

Reproduce from the CAP root after pulling and verifying the official artifact:

    py -3 -B tools/benchmark_openbao.py --image ghcr.io/openbao/openbao@sha256:5046911075e137e154ce49ab051502f4ec7cf367d484ae4a4dce665d9b90561f

The harness creates a uniquely named disposable dev container, no network, no published port, no host mounts, dropped capabilities, 512 MiB memory/1 CPU limits, logging disabled, synthetic randomly generated tokens and values only. The report records only image identity, checks and status. The container was removed at completion. See openbao-benchmark.json for machine-readable evidence. All 13 checks passed, including scoped read, cross-path and write denials, explicit revocation, generated non-exportable RSA signing and verification, signer isolation and cleanup.

The cleanup harness also attempts removal after startup failure or timeout and checks absence using a successful exact-name listing. Unit tests inject startup, removal and listing failures. Absence is an observation, not a guarantee against delayed daemon-side creation; daemon failure requires operator reconciliation.

This is a functional capability smoke test, not a throughput, latency, production security or recovery benchmark. Token TTL was bounded, not waited out. Key export denial applies to the scoped signer; dev root remains privileged. Generated RSA signing is not proof that imported GitHub keys or RS256 JWT construction work. No live provider operation was performed.

## Proposed adoption decision

Prefer provider-native identity whenever sufficient: GitHub Actions GITHUB_TOKEN for job-local operations; OIDC for supported external services; GitHub Apps for external GitHub automation. CAP should govern task and delegation policy and use OpenBao for protected custody/signing where native identity alone cannot satisfy requirements. Avoid building custom vault/crypto. OpenBao is the leading vault candidate because its basic isolation and signing behavior was demonstrated and its licensing is suitable for evaluation; do not declare it production-approved. Infisical remains an alternative, but its edition boundaries and additional operational dependencies must be validated before selection. No license purchase or production installation is authorized by this report.

## Accepted MVP candidate-selection decision (2026-12-02)

Decision CAP-M0-02-D1: select provider-native identity when sufficient and carry OpenBao forward as the sole vault/signing candidate for M2/M4 qualification. Exclude Infisical v0.166.7 from the first MVP evaluation track; retain it in the alternatives register. This is an explicit scope and engineering-cost decision, not a claim that Infisical is inferior, insecure, unlicensed, or incapable.

Rationale: OpenBao has reproducible synthetic evidence for scoped reads, denial, revocation, and non-exportable RSA signing. Infisical has documentary evidence only; its tagged production compose declares application, PostgreSQL, and Redis services, and its relevant edition entitlements and signing integration are unverified. Testing another full stack now would expand work without resolving the selected candidate's remaining production gates. Actual comparative operating cost, throughput, recovery, and security remain unmeasured; no head-to-head runtime conclusion is made.

Reopen evaluation if OpenBao cannot satisfy protected key import and signing, workload authentication, independent recovery, isolation, or acceptable operational cost during M2/M4/M15; also revisit if provider-native capabilities remove the vault requirement. At that point qualify any alternative using pinned artifacts, synthetic fixtures, license/edition review and equivalent negative and recovery tests. Do not make Infisical a production fallback without qualification.

Re-executed the integrated OpenBao harness at aab4e828af9e3b73d1491d78c0be3b36416d25c0: all 13 reported checks including cleanup passed; combined unit tests 8/8 and strict OpenSpec 3/3 passed. See m0-acceptance.md. The selection decision received independent Codex code review without findings at PR #34 head 144e69c536f116ec2ef31f5231139921eed5729f, integrated by 7efd46461e95c1f89741c4769642cea5cd8a60bd with post-merge CI PASS. This is acceptance of the M0-02 scope decision only, not production or security qualification.

## Remaining experiments and risk gates

- CAP-M0-02-D1 accepted for MVP discovery scope. Infisical runtime and entitlements remain NOT TESTED. Reopen the comparison if a defined trigger is reached.
- Native GitHub App sandbox: scoped issuance, explicit resource/permission subset, provider revocation, token opacity. M0-03/M4.
- OpenBao production-like non-dev deployment, TLS, bootstrap, signer import, JWT interoperability, backup/restore, root recovery, security provenance and audit. M2/M4/M15.
- Dynamic database lease and actual expiry, concurrency, revocation and failure recovery. M5/M11.
- Complete independent security and production qualification in the assigned later milestones; M0-02 acceptance does not satisfy them.

## Sources

- OpenBao tagged license: https://github.com/openbao/openbao/blob/v2.7.2/LICENSE (blob f4f97ee5853a2b2ba9121ea21589c706edf7a1cc)
- OpenBao release notes: https://openbao.org/docs/release-notes/2-7-0/
- OpenBao dev mode: https://openbao.org/docs/concepts/dev-server/
- OpenBao policies: https://openbao.org/docs/concepts/policies/
- OpenBao transit: https://openbao.org/docs/secrets/transit/
- Infisical tagged license: https://github.com/Infisical/infisical/blob/v0.166.7/LICENSE (blob 35d53252fdf304d2f39c7d2496e71ae3f6709d22)
- Infisical tagged compose: https://github.com/Infisical/infisical/blob/v0.166.7/docker-compose.prod.yml (blob 623ed5dc22a5e00b1554f4688b152d6249baf2a0)
- Infisical pricing/edition: https://infisical.com/pricing
- GitHub Apps API: https://docs.github.com/en/rest/apps/apps?apiVersion=2026-03-10
- GitHub installation authentication: https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation
- GitHub job token: https://docs.github.com/en/actions/concepts/security/github_token
- GitHub OIDC: https://docs.github.com/en/actions/concepts/security/openid-connect

Source snapshots and documentation are evidence of design and licensing, not of deployed behavior. Recheck version security and edition terms before any production adoption.