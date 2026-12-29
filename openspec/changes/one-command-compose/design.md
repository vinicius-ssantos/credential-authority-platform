## Decisions
- Pause, not stop: a stopped ephemeral runner kept its registration and could not start again. A paused container
  runs nothing, so it cannot reach Docker meanwhile.
- The share goes through the clipboard into a file that exists only for the run.
- Run by the owner; no agent runs it against an instance with real values.

## Risks
- Pausing a busy runner delays or fails its job.
- A runner started while the command runs can reach Docker. It is reported afterwards, not prevented.
- A closed terminal window skips the cleanup; the next run or `stop` is then needed.
