## Context
CAP mediates authority and is itself a high-value target. Inventory evidence identifies references, not effective privileges. Current GitHub validation is advisory; Git Authority Platform is not operational.

## Goals / Non-Goals
Define defensible boundaries, negative-test ownership and residual-risk dispositions. No claim that planned controls are implemented or validated. No production enrollment, privileged implementation, custom cryptography or authorization bypass.

## Decisions
Separate untrusted clients/workloads, Gateway, identity authority, versioned policy/release authority, CAP control plane, protected issuer/custody, typed execution proxy, provider, external evidence and independent recovery. The same physical host or shared privileged service account does not constitute independent protection. Prefer provider-native federation and opaque typed operations. Require verified task context, exact resource and policy version, bounded lifetimes, fail-closed critical decisions and honest external outcome reconciliation. Independently invalidate compromised issuing authority at the provider, never restore compromised keys into active custody, reconcile outstanding grants separately and require negative old-key issuance and positive replacement controls before resumption. Link acceptance tests to later issues; see docs/security/threat-model.md.

## Risks / Trade-offs
A valid bearer may outlive local authorization, a provider may lack revocation or introspection, and shared host compromise may defeat logical separation. Strict denial reduces availability. Git Authority integration is not yet qualified; CI alone does not enforce admission. Keep risks open and block affected production/privileged rollout until qualified.

## Migration Plan
Review after #2 acceptance. Qualify identity/custody/recovery in M2, policy in M3, provider contracts/lifecycle in M4/M5, proxy/audit in M6, integrations in M7-M9, drift in M10 and production recovery/security in M15. No changes to existing consumers before scoped rollout.

## Open Questions
Trust-zone placement, independent admission implementation, clock/recovery objectives, provider-specific capability support and external evidence storage.
