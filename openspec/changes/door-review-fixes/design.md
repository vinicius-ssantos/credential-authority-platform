## Context
`deploy/` runs later with real values, so the owner integrates this change.

## Decisions
The check of `main` fetches from the repository's URL, not from a remote an agent could repoint. It stops mistakes
and unmerged commits; it does not stop someone who can edit the script itself in the owner's checkout.

Not changed here: an agent with a shell on the host, or with the administrator key, can still read values.
