## Context
`vps-owner.ps1` sends the checkout's code to the VPS, and stage C lets an agent run `migrate.py` from `main`.

## Decisions
A rule, stated in `AGENTS.md`. The single operator has no second reviewer, so this is the owner's own reading of
the change, not independent review. Branch protection is not changed: nothing but the rule prevents the merge.
