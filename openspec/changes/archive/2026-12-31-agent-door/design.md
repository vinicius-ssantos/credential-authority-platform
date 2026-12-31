# Design

- Runs beside the executor, so the values never cross another process boundary than the program's.
  The autonomy design drew the front door apart from the executor; this is the single-host form.
- Plain HTTP on loopback or private addresses; TLS and OAuth belong in front and are not built.
- One token, all declared actions: narrower grants are CAP tasks, one per action.
- One request at a time, so an action never runs twice at once.

## Not tested
A real MCP client (Claude Code) connected on loopback; it has not called a tool. Not tested: a cloud agent, a
real service, Windows.
