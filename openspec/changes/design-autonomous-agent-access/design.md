# Design

## Target
    agent (cloud or local) --OAuth--> gateway --workload key--> CAP broker --> provider
The agent holds no provider credential. It receives results, and a short, narrow token only where no typed
operation can do the job.

## What it needs
| Need | Today | To build or decide |
|---|---|---|
| CAP on a host the agent does not administer | owner's computer | a VPS instance; the agent's hosting and server access is removed |
| Reachable by a cloud agent | local only | the gateway's `github.read_file_brokered` path, extended to issues |
| No unlock per use | share pasted by hand | stays unsealed; after a reboot the owner unseals (recommended first) |
| Standing permission | tasks of at most 24 hours | a delegation per agent: operations, repositories, daily budget, expiry |
| Actions beyond reading | GitHub reads | each action is a new typed operation, one change each |
| Short credentials instead of fixed secrets | GitHub only | per provider; some providers cannot |

Automatic unsealing would need a key held by another service. It removes the last manual step and lets whoever
controls the host start CAP, so it is not proposed for the first stages.

## Stages
1. Read only, on the VPS, through the gateway, with a new GitHub App and no other secret. Tasks by the owner.
2. Standing delegation for those reads. The owner renews it, for example every 90 days.
3. Write operations (comment, open a pull request), each approved on its own.
4. Real secrets and rotation on the VPS.

Each stage is used for a period the owner chooses before the next starts.

## Stays with the owner
Installation; granting and widening a delegation (no self-grant); provider approvals such as creating an App or
a key; unsealing after a reboot; recovery.

## Risks to accept
- An agent misled by text it reads can use everything its delegation allows until revoked. Narrow operations and
  budgets bound this; they do not prevent it.
- Whoever administers the host, including the hosting account, controls CAP.
- A sole operator has no independent release or recovery; the stage 3 requirement in `AGENTS.md` would have to
  be waived again, explicitly.
- The agent currently has a hosting connector able to administer servers. While it does, stage 1 gives no
  isolation.

## Owner's decisions before stage 1
1. A real GitHub App on the VPS, with which repositories and until when.
2. Removing the agent's administrative access to that host, and who operates it instead.
3. The rule changes: VPS, gateway and consumer are all excluded today.

## Not verified
The VPS's capacity, the deployed gateway's version and whether it can reach a broker there.
