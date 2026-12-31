- One project, grant and action per Secret: revoking or rotating one does not touch another.
- The original Secret is never changed and nothing is restarted: repointing a service is a separate, owner-integrated
  change, so a migration cannot take a service down.
- A failed copy revokes its grant and declares no action.
- Only text entries within CAP's limits; a Secret with anything else is refused whole and reported.
- Weakness: the agent can read what its own program holds. The owner accepted the rule instead of running it.
