## Decisions
The key stays in a sidecar, not in the workspace: a workspace secret is a secret an agent can read. The task is a
start-up parameter of the sidecar, so no request field or header selects it. The broker is unchanged.

## Risks
The sidecar is a confused deputy for anything inside its workspace; the grant is therefore the boundary.
