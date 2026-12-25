# Roadmap

M0 and M1 accepted (M1 on 2026-12-25 with automated review only, sole operator); the rest planned; dates unset until estimates and dependencies are validated. M15 gates production. Notify owner at M13 before UI implementation.

| Milestone | Priority | Exit criterion | Depends on |
|---|---|---|---|
| M0 - Discovery and feasibility | P0 | Redacted inventory, reproducible comparison, sandbox plan |  |
| M1 - Architecture and governance | P0 | Reviewed threat model, ADRs, OpenSpec | M0 |
| M2 - Secure foundation and recovery | P0 | Verified identity, vault isolation, restore drill | M1 |
| M3 - Policy and capability model | P0 | Deterministic authorization, versioned catalog | M2 |
| M4 - GitHub credential broker | P0 | Sandbox issuance with explicit repositories and permissions | M3 |
| M5 - Lifecycle and revocation | P0 | Verified expiry, reconciliation, rotation and revocation | M4 |
| M6 - Execution proxy and firewall | P0 | Typed operations, bounded execution, redacted audit | M5 |
| M7 - Gateway integration | P1 | Isolated sandbox integration preserving client identity | M6 |
| M8 - Git Authority integration | P1 | Commit-bound independent qualification | M7 |
| M9 - Runtime, workspace and CI integration | P1 | Task and job identities with isolated execution | M8 |
| M10 - Discovery and permission drift | P1 | Redacted scanner and drift detection qualified | M6 |
| M11 - Multi-provider expansion | P2 | Provider-specific contracts and limitations verified | M6 |
| M12 - Privilege intelligence | P2 | Evidence-backed recommendations without escalation | M10 |
| M13 - UI/UX discovery and prototype | P2 | Exception-focused prototype and owner review | M10 |
| M14 - Management interface | P2 | Role-separated metadata-only admin UI | M13 |
| M15 - Production qualification | P0 | Automated security review with owner-accepted risk, recovery and staged migration | M9, M11, M12, M14 |
