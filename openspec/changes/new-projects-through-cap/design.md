## Context

The owner moved one project by hand-run script: recreate with `.env`, empty it, recreate through CAP, compare the
containers' variables.

## Decisions

- The same comparison, in Python so that it is tested with real containers; only running Compose services are emptied.
- Secrets are recognised by name or by a password in a URL. This is a heuristic: it can miss one.
- The weekly task only warns. It reads the files and shows names, never values. No agent runs either tool.

## Risks

Stopped services and programs that read `.env` themselves outside Compose are not tested; the encrypted copy is the way
back.
