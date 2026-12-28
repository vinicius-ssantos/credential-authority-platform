# cap-ci-job-identity Specification

## Purpose
Admit one exact CI job to one task without giving the runner a key.

## Requirements

### Requirement: Only the named job is admitted
A job session SHALL open only to a signed, current, unused token whose audience and pinned claims equal the rule.

#### Scenario: Untrusted repository, workflow, ref or event
- **WHEN** any pinned claim differs or is absent, or the token is unsigned, stale or reused
- **THEN** the request is refused before the provider

### Requirement: The runner holds no CAP key
The workload key SHALL stay off the runner, and revoking the task SHALL refuse later jobs.

#### Scenario: Compromise drill
- **WHEN** the task is revoked and a job presents a new valid token
- **THEN** it is denied

### Requirement: The gate is qualified with real platform tokens
The repository SHALL test the gate with the job's own GitHub OIDC token and published keys, against the synthetic
provider, without writing the token to arguments, files or logs.

#### Scenario: Genuine token from an untrusted ref
- **WHEN** a pull request job presents its token to a rule pinned to a push on `main`
- **THEN** it is refused before the provider

#### Scenario: Trusted run
- **WHEN** a push to `main` presents its token
- **THEN** it reads once, a replay is refused, and after task revocation a new token is denied
