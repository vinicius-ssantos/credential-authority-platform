# credential-backend-evaluation Specification

## Purpose
Evaluate credential backends and native identity reproducibly with versioned evidence, isolated synthetic tests, explicit limitations, and honest candidate-selection decisions without implying production qualification.

## Requirements

### Requirement: Reproducible candidate evaluation
The evaluation SHALL identify versions, edition or licensing evidence, operating dependencies and executed versus unexecuted capabilities.

#### Scenario: Candidate is not executed
- **WHEN** an alternative has only documentary evidence
- **THEN** mark it untested and retain residual risks

### Requirement: Synthetic isolated smoke tests
The benchmark SHALL use disposable isolated infrastructure and synthetic data, emitting only test outcomes and image identity.

#### Scenario: Scoped token is revoked
- **WHEN** a synthetic scoped token is revoked in the isolated backend
- **THEN** subsequent access is denied and only the test result is recorded

#### Scenario: Benchmark completes or fails
- **WHEN** the disposable test finishes
- **THEN** remove its own container and report cleanup outcome

### Requirement: Evidence-bound adoption decision
The evaluation SHALL prefer native identity where suitable and SHALL NOT treat a dev-mode smoke test as production qualification.

#### Scenario: Production qualification is missing
- **WHEN** recovery, isolation or provider-specific integration is not verified
- **THEN** retain the selection as proposed and keep qualification pending
