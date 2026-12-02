## Context
GitHub-native credentials are the proposed first provider strategy. App enrollment, signing, token custody and typed execution are distinct trust domains.

## Goals / Non-Goals
Define a minimal private sandbox and a negative-control repository with synthetic contents. No live key, real installation, write permission, PAT fallback, production or cross-project changes.

## Decisions
Use one private App with a selected-repository installation limited to the positive fixture. Metadata read and contents read only, no webhooks, no account or organization write scopes. Require nonempty exact repository IDs and explicit permission map before issuance. Bind requested scope to verified task, environment, installation and resource. Keep JWT and token inside isolated issuer/executor; agents receive only opaque operation outcomes. See the sandbox plan for provider semantics and test matrix.

## Risks / Trade-offs
A GitHub App root key can authenticate the App and is a separate privileged trust boundary. Provider token expiry does not enforce CAP's shorter task TTL. Provider errors and network failures cannot be treated as proof of revocation. A private repository plan does not enforce branch admission; no writes are in scope.

## Migration Plan
Review this plan with M0-01/M0-02 now accepted. Only after independently qualified M1/M2 controls and scoped enrollment may M4 run real sandbox issuance. Tear down via the independent enrollment authority; preserve only redacted evidence.

## Open Questions
Exact provider account, repository IDs, App registration and supported protected key import mechanism remain unassigned; validate in M4. No live sandbox access is claimed.
