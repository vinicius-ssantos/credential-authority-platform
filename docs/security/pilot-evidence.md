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

NOT_TESTED with the real App after that run: denial of a repository outside the grant, `verify-app` against another
permission, expiry of the pilot. Restart, backup, restore and revocation were run in the drill below.

## Recovery and compromised-key drill (M2-03, #9)

The owner ran these steps on 2026-12-28 with the code of commit `03a51b0` and pasted the output. An agent saw no key
and no share; at the end, on the owner's request, it stopped the instance and deleted the key file, both shares and
the backup without opening them. No agent observed GitHub.

| Step | Observed | Correlation id |
|---|---|---|
| Read before the drill | `allow`, `revoked_confirmed` | `6c5f323ad4874519bc884c3b7972d7d3` |
| Revoke the task, read again | `deny`, `task_revoked` | `2844994d298e4c3694bceca71a088f67` |
| `backup`, `start`, `destroy`, `restore` | completed | |
| Read with the task revoked before the backup | `deny`, `task_revoked`: not resurrected | `2fb28d857771471d8ddd67dcf293bb6b` |
| Read with a new task after restore | `allow` | `f03cb8f971874c879a798e30ae5b489c` |
| New App key generated, old one deleted at GitHub; read | `deny`, `provider_refused` | `9becc281e7e143b9b73ea824faef88a0` |
| `destroy`, `init` with the new key and a new share; read | `allow`, `revoked_confirmed` | `45061bc3a1394005899e59cfadf7ecad` |

Not shown: a task revoked **after** the last backup comes back on restore and must be revoked again (documented
limit); loss of the audit log; recovery identities independent of the operator; recovery time on this machine was
not measured.

## Issues, 2026-12-29 (code `7da6eb2`)

The owner added `issues: read` to the App, generated a new key and recreated the pilot with
`deploy/pilot-recreate.ps1`; the agent ran the reads on the owner's computer under task `task-e69de9071f7e`.

- Listing answered `allow`, empty while the repository had no issue, then issue 1 after the agent created it with
  its own GitHub access (correlation `09f3ecad93004d2dbec851e0ffd54f90`).
- Reading issue 1 returned number, title, state and body (`b30ce4adcb8743b398c382b3d72f5d34`). Both tokens
  were `revoked_confirmed`.
- Reading a file under that task was refused `operation_not_granted`; reading an issue that did not exist,
  `provider_read_failed`.
- Afterwards the pilot was stopped. The owner reports deleting the previous App key.

NOT_TESTED: a pull request number, a denied repository, revocation of the task, restart and restore of this
instance. This is the sole operator's and the agent's own record, not an independent review.
