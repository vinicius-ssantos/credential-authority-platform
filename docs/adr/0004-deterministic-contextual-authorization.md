# ADR 0004: Deterministic contextual authorization

Status: Accepted as design direction (2026-12-25, sole operator, automated review only).
Date: 2026-11-27

## Context
Automate credential governance without increasing blast radius or operator burden.

## Decision
Independent versioned policy, typed capabilities, verified task and delegation, default deny; no LLM grants.

## Alternatives
Provider-native mechanisms or reuse versus direct implementation; validate trade-offs during M0/M1.

## Consequences
Extra constraints require enforcement proxy; catalog must be reviewed.

## Verification
Design acceptance (sole operator): owner integration after automated review; it asserts no tested control. Qualification: link the milestone issue, OpenSpec scenarios, benchmark/test evidence and a dedicated security review with dispositioned findings and owner acceptance before any control is declared qualified. Not production authorization.
