## Why
Prepare M2-01 (#7) identity and registry design while #6 remains open. Authentication, enrollment and authorization must not be conflated.
## What Changes
Define exact identity bindings, verifier inputs, fail-closed behavior, replay and lifecycle requirements and a future test matrix.
## Capabilities
### New Capabilities
- `cap-workload-identity`: scoped workload and administrator identity verification.
### Modified Capabilities
None.
## Impact
Design only. No credential creation, registration, service implementation, external calls or deployment. Implementation and acceptance require M1-02.
