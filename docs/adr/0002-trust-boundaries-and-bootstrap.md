# ADR 0002: Trust boundaries and bootstrap

Status: Accepted as design direction (2026-12-25, sole operator, automated review only).
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Separate admin, consumers, issuer, recovery and untrusted execution; verified OIDC/mTLS; no universal token or circular bootstrap.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
Independent enrollment and trust zone; test identity isolation.

## Verification
Link milestone issue, OpenSpec scenarios, benchmark/test evidence and independent review before acceptance. Not production authorization.
