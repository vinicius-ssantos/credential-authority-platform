# Owner's read-only pilot with a real GitHub App

**Takes effect only if the owner integrates the pull request that adds this file.** It is a risk acceptance by
the sole operator, not a qualification and not an independent or human review.

**Ends 2027-06-30** (owner decision: it takes effect when the owner integrates this date). After that date the instance is destroyed and the key deleted at GitHub, unless the owner
records a new decision.

## Allowed

- One persistent instance (`deploy/`) on the owner's own machine.
- One GitHub App with read-only `contents`, `metadata` and, if the owner adds it, `issues`, installed on at most
  three repositories the owner chooses, none holding secrets, third parties' data or production code.
- The owner alone creates the App, downloads its key, runs `init` and keeps the unseal share. No agent reads,
  receives or asks for the key, the share or a backup.

## Short-lived tokens to the owner's programs

**Takes effect only if the owner integrates the pull request that adds this section**, and only on a pilot the owner
creates with `init --token-delivery`. It is the one case where a provider token leaves CAP.

- A task may hand a program on the owner's computer an installation token that GitHub expires within one hour, with
  `contents:read` or `issues:read` on one repository of the task. No write permission.
- The owner alone grants such a task and runs `token` or `git-credential`. No agent runs them or reads a token.
- Risks accepted: whoever controls the receiving program can copy the token and use it until it expires, and
  revoking the task does not take back a delivered token.

## Not allowed

Write permissions, other providers or secrets, consumers or gateways, production, shared or remote hosts.

## Stop at once

Delete the App key at GitHub and destroy the instance on any doubt about the machine, the key, the share or an
unexplained audit entry.

## Risks accepted

- No independent recovery (#9) and no production qualification (#29); the stage 3 requirement of independent
  release and recovery is waived for this pilot only.
- Docker access or the owner's account equals administrator. An agent running with that access could grant
  itself a task, or read the key store's files and the broker's signing token.
- The signing key in custody signs any bytes the broker token asks for; limiting it to App tokens is code only.
- A leaked App key reads the chosen repositories until it is deleted at GitHub.
- The persistent instance has not run against real GitHub before this pilot.
- Issue titles and bodies are written by whoever can open an issue, and in a public repository that is anyone.
  CAP returns them unfiltered. An agent that reads them may meet text written to steer it, and must treat it as
  data. Choose repositories with that in mind.
- Reading issues has run only against the emulator.
