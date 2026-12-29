# cloudflare-rotation Specification

## Purpose

State what rotating and removing a Cloudflare account API token does, as verified on an empty test account,
before CAP relies on it.

## Requirements

### Requirement: Rotation is qualified against the provider
The qualification SHALL report success only when the provider refuses the previous and the removed value.

#### Scenario: Rotated token
- **WHEN** a child token is rolled
- **THEN** the previous value is refused and the new one is active

#### Scenario: Removed token
- **WHEN** the child is deleted
- **THEN** its value is refused and no test token remains

#### Scenario: Provider keeps an old value
- **WHEN** a previous value stays accepted
- **THEN** the run fails and prints no token value
