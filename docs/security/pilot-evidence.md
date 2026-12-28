# Pilot evidence

[Scope of the pilot](pilot-real-use.md). The owner ran these steps and pasted the output; no agent saw the key or
the share, and no agent observed GitHub. Commit on the machine: `bf22a80`. Windows 11 host, 2026-12-28.

| Step | Observed |
|---|---|
| `init` with the App installed on all repositories | refused: `the App is installed on all repositories` |
| `init` after limiting it to selected repositories | completed |
| `grant`, then `read` with a task name that does not exist | `deny`, `unknown_task` |
| `read` of `README.md` in `cap-sandbox-positive` | `allow`, synthetic content, `revoked_confirmed` |

Correlation id of the allowed read: `15c28e8bacb748a8828d7a4ad8b14e13`.

This shows one read on one day. It does not qualify the instance for anything beyond the pilot.

NOT_TESTED with the real App: restart and unseal, backup and restore, task revocation, denial of a repository
outside the grant, `verify-app` against another permission, expiry of the pilot.
