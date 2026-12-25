## ADDED Requirements

### Requirement: Lease lifecycle
The broker SHALL move a lease only along defined transitions, SHALL record the latest moment its token could
work, and SHALL NOT report a token as revoked without provider confirmation.

#### Scenario: Unconfirmed token passes its bound
- **WHEN** an operator settles leases after the bound
- **THEN** it is recorded as expired and unconfirmed, not revoked

#### Scenario: Provider states no usable expiry
- **WHEN** the lease is unconfirmed
- **THEN** it stays unbounded

### Requirement: Operation firewall
The broker SHALL refuse ambiguous or untyped requests and oversized or redirected provider replies, and SHALL
limit requests per certificate without writing one audit record per refused request.

#### Scenario: Flood
- **WHEN** a client exceeds the limit
- **THEN** further requests are refused with no provider call

#### Scenario: Duplicate key in the body
- **WHEN** a request repeats a field
- **THEN** it is refused
