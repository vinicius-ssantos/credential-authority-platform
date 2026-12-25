# ADR 0003: Provider credential strategy

Status: Accepted as design direction (2026-12-25, sole operator, automated review only).
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Federation first, dynamic issuance second, supported rotation or assisted exceptions; GitHub App sandbox first.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
Provider owns TTL and revocation; test explicit scopes and repository restriction.

## Verification
Link milestone issue, OpenSpec scenarios, benchmark/test evidence and independent review before acceptance. Not production authorization.
