# Workspace sessions (M9-01, lab)

Code an agent runs in a workspace holds no key, no token and no task id. A session proxy (`lab/cap/session.py`),
one per session, holds the workload key and certificate and the task fixed at start; the workspace can only send it
a typed request. The workspace is on its own internal network with the proxy: no broker, custody, provider or
internet, and no volume. `lab/workspace.py` runs this with real containers in CI.

## With the existing MCP servers

- **mcp-code-sandbox** runs untrusted code. Its containers get no network and no credential, and `lab/code_sandbox.py`
  checks this with the sandbox's own tool layer beside a running lab: the code reaches no CAP part and reads no
  private key, while the trusted side reads through a session and passes only the content in. No sandbox rule
  changes. Run by hand (the repositories are private to each other in CI); see the evidence below.
- **mcp-dev-workspace** runs tasks as processes of the operator's own account. Such a process can use Docker, so it
  cannot be isolated from custody there. It is for trusted code only, as its own instructions already say.

## Evidence

2026-12-28, cloud Linux container: `lab/code_sandbox.py` 11/11 against mcp-code-sandbox
`5e0c6e84fed06ae0d27d7744793f52294c3d0d4d`. CAP commit: the one that added this section.

## Limits

- Lab identities and the emulator. Nothing here runs with a real credential or provider.
- Whoever controls Docker controls every session.
- The proxy signs any typed request from its workspace: everything in the workspace shares the session's grant.
- Binding a task to a session is done by whoever starts the proxy; there is no service that issues sessions, and
  the lab's identities are enrolled at start-up only.
- NOT_TESTED: integration with mcp-dev-workspace or mcp-code-runtime, a container escape, the persistent instance.
