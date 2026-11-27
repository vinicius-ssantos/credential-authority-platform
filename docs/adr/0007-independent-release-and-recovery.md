# ADR 0007: Independent release and recovery

Status: Proposed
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
Link milestone issue, OpenSpec scenarios, benchmark/test evidence and independent review before acceptance. Not production authorization.
