# Validation and governance baseline

Status: discovery-only; not an independent release authority.

The private repository on the current GitHub plan reports main as unprotected and the branch rules API returns 403. No plan change, public visibility change, or bypass is authorized. GitHub Actions are enabled with read-only default workflow permissions. The validation workflow explicitly requests only contents: read (the `identity` job adds id-token: write), uses GitHub-hosted runners, commit-pinned actions, locked OpenSpec tooling, strict validation, and synthetic unit tests. It does not use real secrets. Since 2026-12-25 it can fall back to an owner-operated persistent self-hosted runner (see "Runner fallback" below). Docker smoke evidence remains separately recorded.

CI results are evidence, not enforced admission control. A clean GitHub merge status does not demonstrate branch protection. For this planning-only phase, require exact-head review and successful validation before any integration. Do not claim an enforced gate. M1-02 must qualify independent merge/release authority (including Git Authority compatibility) before privileged implementation or production qualification. Keep incomplete OpenSpec changes open.

Residual risks: an authorized repository writer can bypass the voluntary workflow by direct push; GitHub-hosted infrastructure and package registry availability are external dependencies. Never grant production credentials to this workflow.

## Runner fallback (2026-12-25, requested by the owner)

Both jobs read `vars.CI_DOCKER_RUNS_ON` and default to GitHub-hosted runners. The variable is set
by the owner, or by the autoscaler in `ci-self-hosted-runner` when a hosted job fails without ever
starting. On the fallback, pull request code runs on the owner's machine with that machine's Docker
socket, which amounts to administrator access to its Docker host: anyone or any agent able to push a
branch here can run code there. The repository must stay private while the variable can be set, and
CI evidence from that runner is less independent than hosted evidence.
