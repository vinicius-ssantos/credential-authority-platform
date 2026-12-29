## Context
Owner decision on 2026-12-29: secrets hurt on their computer today, and the aim is one CAP on their VPS with the
computer as a client. This is step 1 of three (delivery, remote client, VPS), with synthetic values.

## Decisions
- Delivery into one process's environment, not a file. The value leaves CAP, unlike every other operation.
- All or nothing: a request with one name outside the task gets nothing.
- Two custody identities: a write-only token for the owner's tool, read in the broker's token. The broker may renew
  the writer by its accessor, which does not let it use it.
- The manifest names what a program wants and grants nothing: the owner's grant prints the names.
- The pilot instance has no secret store.

## Risks
- The receiving program can leak what it receives. Isolation of that program is not part of this change.
- On one machine, whoever has Docker reads everything. This is what moving CAP to the VPS is meant to change, and it
  is not done here.
