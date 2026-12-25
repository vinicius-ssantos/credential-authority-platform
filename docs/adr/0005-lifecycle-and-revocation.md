# ADR 0005: Lifecycle and revocation

Status: Accepted as design direction (2026-12-25, sole operator, automated review only).
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Separate authorization, credential and operation lifetimes; reconcile external outcomes; never conflate blocked with revoked.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
State and concurrency complexity; fault injection required.

## Verification
Link milestone issue, OpenSpec scenarios, benchmark/test evidence and independent review before acceptance. Not production authorization.
