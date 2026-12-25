# ADR 0007: Independent release and recovery

Status: Accepted as design direction (2026-12-25, sole operator, automated review only). Independent release authority is required only at stage 3; see cap-independent-admission.
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Separate CAP policy/deploy authority from agent development; external break-glass and root governance.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
Recovery drills and independent evidence mandatory; no self-modification of privilege boundary.

## Verification
Design acceptance (sole operator): owner integration after automated review; it asserts no tested control. Qualification: link the milestone issue, OpenSpec scenarios, benchmark/test evidence and a dedicated security review with dispositioned findings and owner acceptance before any control is declared qualified. Not production authorization.
