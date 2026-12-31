# Security review of the VPS secret path, 2026-12-31

An automated review by the agent that wrote most of this code. **It is not independent or human review.** Code at
`main` af56cd1: `migrate.py`, `k8s_secret.py`, `executor.py`, `door.py`, `cap.py`, `vps-owner.ps1`, `vps-owner.sh`
and the CI workflow, plus read-only checks of the VPS and the owner's PC. Nothing was exploited.

**Not reviewed:** broker, policy and custody code, images and dependencies (scanned separately), performance.
No critical finding.

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | High | An agent may integrate code under `deploy/` that later runs with real values and the share, and may run `migrate.py` from `main`. PR 127, a change to `migrate.py`, was integrated and run by the agent. | Fix: only the owner integrates `deploy/` and `lab/cap/` (rule, this change). |
| 2 | High | The CI runner on the owner's PC has the Docker socket and runs pull request code before anyone reads it. The same PC holds the SSH key with sudo on the VPS and the CAP backups. The repository is private. | Owner decision, 2026-12-31: CI leaves that PC. The runner of this repository was removed and `CI_DOCKER_RUNS_ON` deleted. Runners of the owner's other repositories on the same PC are outside this review. |
| 3 | Medium | Windows clipboard history is on. The share and typed values pass through the clipboard. | The owner script now warns. **Open: the owner turns it off and clears it.** |
| 4 | Medium | Some values appear to be shared by two Secrets (MCP bearer token; Redis password and URL), judged by their names. Rotating one side alone would break the pair. | Do not rotate those with `-Rotate` until both sides are handled. |
| 5 | Low | `executor.py` puts values in the environment of the program and its children. Root and the same user can read it. | Accept: residual of the shared VPS. |
| 6 | Low | A rotation that fails to apply leaves the new value in CAP; the next run of the action applies it without a restart. It is reported. | Accept. |
| 7 | Low | Original Secrets remain and keep old values after a rotation. | Accept until the owner removes them. |

Checked without finding: values travel on standard input or in memory, not in arguments or output; `k3s` secret
encryption at rest is enabled; the state directory is `700` and the identity and actions files `600`; no share or
backup was left on the VPS; reserved and loader variable names are refused.

Still required before any production claim: the owner's written acceptance of the residual risk, measured SLO and
RPO, and signed evidence (issue #29).
