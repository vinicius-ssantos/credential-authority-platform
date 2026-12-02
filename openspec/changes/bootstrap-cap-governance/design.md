## Context
CAP governs workload access; existing Gateway, Git Authority and CI retain independent responsibilities. Prefer provider-native identity and vetted components.

## Goals / Non-Goals
Goals: reproducible discovery, trust model, proposed ADRs, scoped sandbox and traceable acceptance gates.
Non-goals: production deployment, real issuance, custom crypto or automatic escalation.

## Decisions
Start with one modular repository; split only with justified isolation/release needs. Separate authorization from provider credential lifetime. Inventory metadata only, use synthetic fixtures. Require independent release/recovery, fail-closed policies, typed proxy and no raw secrets to agents. Benchmark candidate dependencies in M0.

## Risks / Trade-offs
Centralized outage and issuer compromise require segmentation and recovery. Provider capability mismatch requires explicit support matrix. Threat model and architecture decisions remain pending review.

## Validation baseline
Use read-only hosted CI with pinned actions, locked tooling and synthetic tests. CI is advisory until independent admission enforcement is qualified in M1-02; record the private-plan branch protection limitation explicitly.

## Migration Plan
No consumer changes now. Qualify sandbox, stage canary with rollback, selectively migrate after M15 and scoped authorization.

## Open Questions
Actual inventory, trusted host, root key provisioning, editions/licenses, policy engine, recovery targets, GitHub plan constraints, independent review and branch rules.
