## Context
CAP requires scoped custody, signing and revocation. Native identity can avoid an unnecessary credential broker on supported paths.

## Goals / Non-Goals
Compare deployment, licensing, lifecycle, signer isolation and operator burden. No production qualification, performance claims, live GitHub App setup or paid edition purchase.

## Decisions
Pin official OpenBao image by digest; run isolated dev-mode smoke tests with synthetic tokens, no network, published ports, mounts or persistent data. Capture only boolean outcomes. Compare Infisical edition and dependencies from published documentation; clearly distinguish unexecuted scenarios. Use provider-native identity first. Candidate decision pending M1/M2 review.

## Risks / Trade-offs
Dev mode cannot establish production TLS, unseal, backup or HA. Native federation still requires trust enrollment. Infisical entitlements may change. Supply-chain provenance and security review are separate gates.

## Migration Plan
No migration now. Revalidate release/security status, provision isolated test trust boundaries, qualify signer import and recovery in M2/M4.

## Open Questions
Exact edition entitlement, production topology, key import and recovery, dynamic database leases, independently verified deployment and native provider sandbox.
