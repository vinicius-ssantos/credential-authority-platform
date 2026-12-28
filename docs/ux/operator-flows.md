# Operator flows: prototype and page

## Prototype (M13-01, #27)

[prototype.html](prototype.html) maps five flows with mock data: connect a repository, exception, simulate, incident
and recovery. The owner was shown it before any implementation and approved it on 2026-12-28.

Findings, measured with Playwright at 360 px in light and dark: no text under 4.5:1 contrast, every input labelled,
controls at least 44 px high, no horizontal overflow. NOT_TESTED: screen readers, keyboard-only use beyond focus
styles, and any user other than the owner.

## Page (M14-01, #28)

`deploy/ui.py`, described in [the instance guide](../../deploy/README.md). The same measurements were repeated on the
page against a running synthetic instance, with no console error.

| Role | May |
|---|---|
| viewer token | see tasks, use, denials and events; simulate the policy |
| operator token | also create and revoke tasks and stop the instance |

Residual risks: anyone who has the operator address has those three actions, and a process of the same user on the
machine can already do more through Docker. Roles separate what a shared screen or link can do, not operating system
users. The simulation evaluates the policy only, not the provider or custody. NOT_TESTED with the real pilot.
