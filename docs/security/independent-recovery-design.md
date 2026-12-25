# M2-03 - Independent recovery and incident response (design draft)

Issue #9. BLOCKED on #6, #7 and #8. This draft defines a recovery protocol, not an operational break-glass mechanism. No live credentials, provider resources, infrastructure or service operations were created.

## Roles and independence

| Role | Responsibility |
|---|---|
| Independently authorized incident coordinator | Establish incident scope and deny affected activity; preserve independently verifiable evidence |
| Independent provider recovery authority | Disable compromised issuing authority, reconcile outstanding grants and authorize replacement enrollment in the scoped provider sandbox |
| Independent custody recovery authority | Restore only verified artifacts into quarantine, control seal and backup custody independently of CAP |
| Independent evidence / admission authority | Verify freshness, minimum trusted checkpoint, policy, exact artifact and resumption criteria; not controlled by the candidate developer |
| CAP runtime / workload | No independent recovery credentials, no policy override, no self-resumption |

These may be machine-operated identities under separately enforced policy; no routine per-PR human gate is introduced. No agent can approve its own authority. Independent service identities alone are insufficient if the same untrusted host administrator can modify them all.

## Incident and restore lifecycle

1. **DETECTED -> CONTAINING:** establish incident scope using independently verified identities and resource bindings; deny affected new issuance and execution. Preserve redacted evidence.
2. **CONTAINING -> QUARANTINED:** disable compromised provider issuing authority using the independent recovery path. Record confirmed, pending, unsupported or unknown; independently reconcile outstanding grants, including possible out-of-band issuance. Local deny is not provider revocation. If containment remains uncertain, keep affected scope NO_GO.
3. **QUARANTINED -> RESTORING:** verify backup provenance, integrity, scope and compatibility. Restore into isolated quarantine, never overwrite the sole current independent evidence or restore a compromised key into active custody.
4. **RESTORING -> RECONCILING:** compare snapshot policy, grant and key state with authenticated current external evidence and provider observations. Validate the independently trusted minimum checkpoint; neither snapshot nor a restored anchor may establish its own freshness. Missing, ambiguous, older or incomplete observations deny activation. Do not restore revoked grants, disabled identities, used one-time assertions or compromised issuers. Re-enrollment requires fresh independent authorization, not implicit revival.
5. **RECONCILING -> VERIFYING:** verify continued denial of affected old authority; test negative old-key issuance and positive replacement on an isolated provider fixture where applicable, and separately verify outstanding grant status. A timeout, outage or missing resource cannot establish a successful denial. Verify current policy, isolation, exact release evidence and telemetry.
6. **VERIFYING -> SCOPED_RESUME:** only independently authorized and qualified scopes resume; record actual timestamps, state, evidence and residual risks. Any failed, unsupported or unknown prerequisite keeps affected scope NO_GO. No automatic unrestricted resume or blind retry.

Transitions must be idempotent and reconcile actual external effects after ambiguous responses. Recovery material and raw credentials stay outside logs, Git, evidence and the LLM. Use an independently protected evidence checkpoint and separately controlled recovery access; an ordinary backup copy is not an independent anchor.

## Proposed non-production measurement targets (not measured or approved)

| Metric | Proposed lab target | Measurement definition |
|---|---|---|
| Local containment time | <= 60 seconds | From recorded independently authenticated incident declaration to confirmed denial of affected issuance/execution in all tested entry points |
| Restore verification time | <= 30 minutes | From authorized restore start to verified quarantine restoration and reconciliation in the bounded synthetic lab |
| Metadata RPO | <= 5 minutes | Age of latest verified recoverable metadata relative to incident reference time; report actual missing committed records |
| Security-state RPO | No resurrected revoked grants, disabled identities or invalidated issuers | Compare against current independent evidence and provider state; any unauthorized resurrection is a failure |
| External containment / full resumption | Measure; target TBD after provider tests | From incident declaration to provider-confirmed containment, and separately to independently authorized scoped resumption |

Targets are provisional engineering hypotheses, not promised production SLOs. Use monotonic elapsed time plus UTC event timestamps, exact test scope, sample count, dependencies and result. Record missed targets and censored/incomplete runs; do not count an unverified outage as successful recovery. Never bypass containment to achieve RTO. Production targets require M15 qualification.

## Future test matrix (all operational cases NOT RUN)

| ID | Required evidence |
|---|---|
| REC-01 | CAP and Gateway unavailable; scoped independent recovery remains authorized |
| REC-02 | Compromised issuer isolated; all tested affected local issuance/execution paths deny |
| REC-03 | Independent provider-side invalidation; healthy negative old-key issuance and positive replacement controls |
| REC-04 | Outstanding grants independently reconciled, including uncertainty and out-of-band scope |
| REC-05 | Integrity-verified backup restored in quarantine; revoked grants and compromised keys not reactivated |
| REC-06 | Missing, stale, conflicting or unverifiable independent evidence denies activation |
| REC-07 | Rollback of restored anchor or replay state cannot reauthorize old operations |
| REC-08 | Unseal/recovery identities and backup access isolated from runtime/runner |
| REC-09 | Timeout, ambiguous effect or unavailable provider keeps scope NO_GO and supports reconciliation |
| REC-10 | Wrong project/environment recovery and unauthorized self-resume denied |
| REC-11 | Redacted evidence and canary scan; no secrets in metadata/logs/output |
| REC-12 | Measured containment, restore, RPO and resumption evidence; failed targets do not relax security |

M2-03 qualification uses the scoped non-dev lab after #6/#7/#8; real provider-specific REC-03/04/09 evidence depends on M4/M5 capabilities and must remain explicitly NOT RUN or unconfirmed until exercised. No affected provider scope is enabled solely by M2 laboratory completion. M15 gates production. See cap-threat-model permanent spec and ADR 0007.

## Synthetic drill (stage 1)

Run by `python3 -B lab/run.py`. One operator, one Docker daemon, provider emulator: nothing here is
independent recovery or provider containment.

| ID | Lab result |
|---|---|
| REC-01 | Key replacement and restore verification run with the broker stopped. Gateway is not part of the lab. |
| REC-02 | Contained principal denied. |
| REC-03 | Emulator only: retired key refused, replacement accepted. Real provider NOT_TESTED. |
| REC-04 | NOT_TESTED: outstanding provider grants after a compromise. |
| REC-05 | Restore into an isolated node; a pre-incident key is identified and refused. |
| REC-06 | Missing, unreadable or shortened ledger refuses. |
| REC-07 | Shortened ledger detected by its checkpoint; rolling both back together is NOT detected. |
| REC-08 | Broker cannot reach the restored node or the ledger. Separate recovery identities: NOT_TESTED. |
| REC-09 | Ambiguous issuance recorded `unknown` (issuance scenarios). Unavailable recovery provider: NOT_TESTED. |
| REC-10 | Broker cannot release its own containment. Wrong project or environment recovery: NOT_TESTED. |
| REC-11 | Recovery, backup, incident tokens and unseal share absent from outputs. |
| REC-12 | One local sample: containment 0.7 s, restore verification 19.2 s. Metadata RPO not measured; the audit log has no backup. |

## Offline rollback experiment

The test-only module tests/test_recovery_fixture.py creates disposable SQLite metadata fixtures, uses the actual SQLite backup API, commits later fixture revocations, then restores the older snapshot into a different quarantine file. A fixed-fixture read-only comparison detects revoked grants, invalidated issuers, disabled identities and consumed assertions; it refuses absent/corrupt/incomplete/unknown, stale or conflicting records and wrong scope. Its positive result is FIXTURE_RECONCILED_ONLY, never permission to activate a restored service. Both files and the hardcoded minimum checkpoint are controlled by the same test identity: the experiment cannot establish independent freshness, provider revocation, signature validity, physical isolation or real RTO/RPO. All REC-01 through REC-12 operational cases remain NOT RUN. No production databases, backups, keys or services are touched.

Reproduce with `py -3 -B -m unittest discover -s tests -p test_recovery_fixture.py -v` (Windows) or `python -B -m unittest discover -s tests -p test_recovery_fixture.py -v`. Temporary fixture files are cleaned up by unittest.

## Integrated design evidence

PR #40 exact head 41dfb093ae78a9ef59db91c7ce0df8abdce07420 received [Codex code review without findings](https://github.com/vinicius-ssantos/credential-authority-platform/pull/40#issuecomment-7346177113) and [CI PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46886363353). Merge 09bdf334a5f1530742dc6f95e541dc7212296a1e passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46888170496). Local suite 32/32, strict OpenSpec 9/9 at reviewed head. Design and fixture evidence only; all REC operational tests remain NOT RUN.
