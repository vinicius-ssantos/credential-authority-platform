# CI job identity (M9-02, lab)

A job gets CAP access through `lab/cap/jobgate.py`, a session that runs **off the runner** and opens only to a
GitHub Actions OIDC token matching one exact rule: audience, repository and owner ids, workflow, reusable workflow,
ref, event and runner environment. No prefix or pattern is accepted, a token opens the session once and tokens
older than ten minutes are refused. The runner holds no CAP key. `lab/jobs.py` checks this in CI with a synthetic
issuer.

## Prefer the platform's own identity

- For GitHub itself use the job's `GITHUB_TOKEN` with the least `permissions`; CAP adds nothing there. This
  repository's workflow asks for `contents: read` only.
- Where a provider accepts OIDC federation, federate with it directly instead of storing a secret in CI.
- Use a CAP gate only for what neither covers.

## If a pipeline is compromised

1. Revoke the task the gate is bound to: running and later jobs are refused at once.
2. Stop the gate.
3. Find what was read in the audit log, then fix the workflow or branch protection before a new task.

## Runner evaluation (2026-12-28)

The fallback runner for this repository (`ci-self-hosted-runner`, commit `d0b27e4`) is **persistent** and mounts
the **Docker socket** of the operator's machine; so do other repositories' Docker runners there. Any job on them can
control Docker, which is administrator of that machine's containers and volumes.

- It holds no CAP key, but it shares a machine with the read-only pilot. A hostile job could take the pilot's
  volumes, or use it while it runs. **Keep the pilot stopped while such runners run, or move one of the two.**
- An ephemeral runner (`RUNNER_EPHEMERAL=true`) limits what one job leaves to the next; it does not limit what a
  job can do with the Docker socket.
- GitHub-hosted runners, the workflow's default, are disposable and separate from the operator's machine.

## Limits and NOT_TESTED

- A real GitHub OIDC token was never verified: the claim names follow GitHub's documentation, and fetching GitHub's
  signing keys (and their rotation) is not implemented.
- Used token ids are kept in memory: restarting the gate allows one replay within ten minutes.
- The lab identity and emulator stand for the provider. No deployment of the gate exists.
