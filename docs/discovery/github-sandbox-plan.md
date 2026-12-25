# M0-03 - GitHub App sandbox plan

Status: M0-03 design accepted; dependencies #2 and #3 accepted and closed. Issue #4. A first live run is recorded in `docs/security/github-sandbox-evidence.md`; the State column says what ran. This plan is not an authorization grant.

## Isolation and permission matrix

Proposed fixture names: cap-sandbox-positive and cap-sandbox-negative; both private, synthetic files only. App is private, no webhook and no user OAuth flow. Independent enrollment authority installs on the positive repository only, selected repository mode. The negative fixture remains outside installation. Exact numeric IDs must be recorded only after explicit sandbox enrollment; do not substitute a production repository.

| Operation | Native permission | CAP decision |
|---|---|---|
| Read repository metadata | Metadata read (mandatory GitHub App permission) | Allowed only on positive fixture and verified task |
| Read synthetic fixture content | Contents read | Allowed only on positive fixture and verified task |
| Issue installation token | App JWT, explicitly scoped installation and repository IDs | Issuer only; never agent-visible |
| Revoke current token | Installation token | Issuer/executor only; no other token access |
| Write files, refs, issues, PRs, workflows, checks | Not granted | Deny |
| Account, org, administration, secret or runner access | Not granted | Deny |
| Negative or unknown repository | Not installed | Deny |

No broad default scope, PAT fallback, scope expansion in response to errors or arbitrary HTTP target. Requests must use canonical resource IDs and exact typed operations; validate response permissions and repositories (including pagination when needed). No real secrets in fixtures.

## Root key procedure (future M4, not executed)
1. Independent enrollment authority verifies sandbox-only scope and creates App registration via supported GitHub mechanisms. Enrollment is not performed by the consuming agent.
2. Generate the App key through the provider-supported interface; transfer directly into isolated protected signing custody using a verified procedure. Never expose the key to an LLM, source control, shell history, CI or logs. Verify public fingerprint and restrict signer to the issuer identity. If protected import cannot be verified, stop; do not fall back to plaintext custody.
3. Issuer constructs RS256 App JWT, within provider time constraints (maximum 10 minutes); use trusted clock and verified App identity. JWT and installation token remain internal. Use explicit nonempty repository_ids and permissions on every issuance request; reject unknown or excess responses.
4. Maintain independent access to App settings and recovery. Stop local grants, reconcile outstanding provider tokens, remove installation and delete obsolete App key via the independent authority when retiring. Verify each action; do not claim key deletion alone revokes outstanding installation tokens.

GitHub documents a one-hour installation token lifetime. CAP task authorization may expire earlier; the executor must deny locally even when the provider token remains valid. Explicit revocation uses DELETE /installation/token with the token being revoked. Verify provider success and denied subsequent private fixture access; a network error is not success.

## Acceptance test plan

| ID | Test | Expected outcome | State |
|---|---|---|---|
| GH-01 | Valid sandbox task, explicit repo ID and read scopes | Issue internal token; response scope and expiry verified | PASS (agent-started) |
| GH-02 | Read synthetic private file | Expected marker matches internally; metadata result only | PASS (agent-started) |
| GH-03 | Empty or omitted scope fields | Local deny; no provider request | NOT RUN |
| GH-04 | Unknown/negative repo or installation | Local deny; separately verify provider denies negative private repo with positive token | PASS (agent-started) |
| GH-05 | Request write scope or typed write | Local deny; controlled provider negative write probe only on positive fixture with no write grant | PARTIAL |
| GH-06 | Expired, wrong audience or replayed task | Local deny; no issuance or execution | NOT RUN |
| GH-07 | CAP task expires before provider token | Local deny independently of provider TTL | NOT RUN |
| GH-08 | Provider token expires | Private fixture read denied; actual elapsed expiry evidence | NOT RUN |
| GH-09 | Explicit revoke | Provider 204 and subsequent private read denied; no token in evidence | PASS (agent-started) |
| GH-10 | Revocation timeout / provider failure | Local deny; unconfirmed, reconcile; no false success | NOT RUN |
| GH-11 | Signer export/access isolation and invalid JWT | Unauthorized access denied; no key or token disclosure | PARTIAL |
| GH-12 | Cleanup and independent recovery | Remove only owned sandbox resources; verify final state, report unknowns | NOT RUN |
| GH-13 | Log and agent output redaction with synthetic canary | No raw credential, JWT or sensitive payload in evidence | PASS (agent-started) |

For provider denials distinguish authentication/authorization denial from timeout, rate limit, missing fixture or provider outage. Confirm positive control before negative tests. Abort if a write unexpectedly succeeds; isolate and report incident. Record test ID, exact CAP commit, policy version, sanitized status category, timestamp and outcome only; no request headers, raw body or credentials.

## Source references
- https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app
- https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app
- https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps
- https://docs.github.com/en/rest/apps/installations?apiVersion=2026-03-10
- https://docs.github.com/en/rest/apps/apps?apiVersion=2026-03-10

Dependencies #2 and #3 closed after post-merge CI runs 46809060417 and 46874378430, respectively. Prior sandbox design review at c8439e018d18a3d4d720ead07617341dbd6be327 found no issues; CI 46806711163 passed. Final design head ac3bcbefbe6093ab9bb52b82ff199934c2b9f456 passed independent Codex code review without findings and CI 46874673559; merge bf237626710b015082538ff78ce1fe73e48107fc passed post-merge CI 46874977876. Acceptance is planning only; the 13 listed live provider tests remain NOT RUN. M1-01 additionally requires provider-side containment of compromised issuing authority, negative old-key issuance and positive replacement controls before recovery (see docs/security/threat-model.md). Provider semantics are documentation evidence only. Recheck API support, account constraints, signer import, enrollment and cleanup at M4.

Live results and their limits: `docs/security/github-sandbox-evidence.md`.
