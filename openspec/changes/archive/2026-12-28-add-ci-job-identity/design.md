## Decisions
The gate reuses the workspace session and adds admission: the runner presents its platform token and never holds a CAP key. Rules pin exact claim values. Keys come from a file, not from the token.
