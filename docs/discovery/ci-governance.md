# Validation and governance baseline

Status: discovery-only; not an independent release authority.

The private repository on the current GitHub plan reports main as unprotected and the branch rules API returns 403. No plan change, public visibility change, or bypass is authorized. GitHub Actions are enabled with read-only default workflow permissions. The validation workflow explicitly requests only contents: read, uses GitHub-hosted runners, commit-pinned actions, locked OpenSpec tooling, strict validation, and synthetic unit tests. It does not use real secrets or persistent runners. Docker smoke evidence remains separately recorded.

CI results are evidence, not enforced admission control. A clean GitHub merge status does not demonstrate branch protection. For this planning-only phase, require exact-head review and successful validation before any integration. Do not claim an enforced gate. M1-02 must qualify independent merge/release authority (including Git Authority compatibility) before privileged implementation or production qualification. Keep incomplete OpenSpec changes open.

Residual risks: an authorized repository writer can bypass the voluntary workflow by direct push; GitHub-hosted infrastructure and package registry availability are external dependencies. Never grant production credentials to this workflow.
