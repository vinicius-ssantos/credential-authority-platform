# cap-review-fixes Specification

## Purpose
Keep the agent door and its scripts within the fixes found by review.

## Requirements

### Requirement: Only merged code is sent
The owner script SHALL refuse to send a commit that is not in `main`.

#### Scenario: A local commit
- **WHEN** the checkout has a commit that is not in `main`
- **THEN** nothing is sent

### Requirement: One action name, one Secret
The migration tool SHALL refuse an action name that another Secret holds.

#### Scenario: Colliding names
- **WHEN** `a-b/c` is migrated and `a/b-c` is migrated or rotated
- **THEN** it is refused

### Requirement: Bounded input
The door SHALL NOT hold more than its message limit while reading a line.

#### Scenario: An oversized line
- **WHEN** a line over the limit arrives
- **THEN** it is refused once and the next line is served
