# Workspace sessions (M9-01, lab)

Code an agent runs in a workspace holds no key, no token and no task id. A session proxy (`lab/cap/session.py`),
one per session, holds the workload key and certificate and the task fixed at start; the workspace can only send it
a typed request. The workspace is on its own internal network with the proxy: no broker, custody, provider or
internet, and no volume. `lab/workspace.py` runs this with real containers in CI.

## Limits

- Lab identities and the emulator. Nothing here runs with a real credential or provider.
- Whoever controls Docker controls every session.
- The proxy signs any typed request from its workspace: everything in the workspace shares the session's grant.
- Binding a task to a session is done by whoever starts the proxy; there is no service that issues sessions, and
  the lab's identities are enrolled at start-up only.
- NOT_TESTED: integration with mcp-dev-workspace or mcp-code-runtime, a container escape, the persistent instance.
