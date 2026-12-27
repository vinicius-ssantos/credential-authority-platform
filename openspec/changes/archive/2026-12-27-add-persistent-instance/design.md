## Context
One owner, one machine. The lab already has the services; what is missing is persistence and operations.

## Goals / Non-Goals
Survive restarts and disk loss, start with nothing granted. Not: high availability, independence, secret delivery, gateway use.

## Decisions
- Reuse the lab's containers and broker code under fixed names.
- One unseal share, printed once to a file outside the repository, never stored by CAP.
- The signing token is periodic and renewed by the broker; the root token is revoked at enrollment.
- Backup is a cold copy of every volume; restore issues new custody TLS material.
- Task lifetime stays at most 24 hours.

## Risks / Trade-offs
Docker access equals administrator. The backup holds private keys. Lost share means a new instance.

## Migration Plan
`destroy` removes everything the tool created.

## Open Questions
Owner authorization for a real App key; a second machine or account to separate the agent from the administrator.
