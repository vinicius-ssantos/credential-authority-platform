## ADDED Requirements

### Requirement: A longer delegation is bounded per day
CAP SHALL accept a task longer than 24 hours only with a daily request limit, for at most 90 days, and SHALL
refuse requests beyond that limit within any 24 hours.

#### Scenario: Limit reached
- **WHEN** the day's requests are used
- **THEN** the next one is refused until older ones are 24 hours old

#### Scenario: Pilot
- **WHEN** a standing delegation is asked of the pilot
- **THEN** it is refused
