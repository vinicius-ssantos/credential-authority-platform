# ADR 0006: Secret custody and typed proxy

Status: Accepted as design direction (2026-12-25, sole operator, automated review only).
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Agent-facing proxy only; no raw secrets, arbitrary URLs or token passthrough; segregate signer/provider keys.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
Proxy sensitive; validate parameters, sanitize output, limit operations and audit.

## Verification
Link milestone issue, OpenSpec scenarios, benchmark/test evidence and independent review before acceptance. Not production authorization.
