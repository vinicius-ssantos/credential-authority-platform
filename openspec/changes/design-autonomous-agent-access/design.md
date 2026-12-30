# Design

## Target
    agent (cloud or local) --OAuth--> front door --workload key--> CAP broker --> provider or executor
CAP runs on its own small machine, with no gateway or other service on it. The agent holds no provider
credential and no secret. It asks for a named action and receives the result.

## What it needs
| Need | Today | To build or decide |
|---|---|---|
| CAP on a host the agent does not administer | owner's computer | a dedicated VPS; a running cost |
| Reachable by a cloud agent | local only | an authenticated endpoint; the gateway or a small front door calls CAP |
| Standing permission, from stage 1 | tasks of at most 24 hours | a delegation per agent: actions, targets, daily budget, expiry, revocation |
| "Start this service with its secrets" | owner runs `cap-up.ps1` | a named action; an executor on the service's host that fetches that service's secrets and recreates it |
| No unlock per use | share pasted by hand | stays unsealed; after a reboot the owner unseals |

The executor is the sensitive part. It runs only the commands the owner declared for a service and returns
status, never output that can carry values. The agent must not administer the service's host either: whoever
runs Docker there can read a container's environment.

Automatic unsealing would need a key held by another service and lets whoever controls the host start CAP, so
it is not proposed for the first stages.

## Stages
1. The dedicated machine, a standing delegation and one action: recreate one low-criticality service with its
   secrets. Only that service's secrets are stored there. Rehearsed with synthetic values first.
2. The other services, one at a time.
3. GitHub reads and writes as typed operations.
4. Rotation where the provider allows it.

Each stage is used for a period the owner chooses before the next starts.

## Alternative considered
A ready-made secret manager would remove the `.env` handling with far less to maintain. It hands values to the
service, or to whoever may read them, and would not by itself give an agent actions without the value, under
policy and audit. If that is not wanted, the alternative is the better choice. No product was evaluated here.

## Stays with the owner
Installation; granting and widening a delegation (no self-grant); provider approvals such as creating an App or
a key; unsealing after a reboot; recovery.

## Risks to accept
- An agent misled by text it reads can use everything its delegation allows until revoked. Narrow operations and
  budgets bound this; they do not prevent it.
- Whoever administers the CAP host, including the hosting account, controls CAP.
- Real secrets reach a server in stage 1. A broken action can take the service down.
- A sole operator has no independent release or recovery; the stage 3 requirement in `AGENTS.md` would have to
  be waived again, explicitly.
- The agent currently has a hosting connector able to administer servers. While it does, stage 1 gives no
  isolation.

## Owner's decisions before stage 1
1. Pay for a dedicated machine for CAP.
2. Which single service goes first, and accept its real secrets on a server.
3. Removing the agent's administrative access to both hosts, and who operates them instead.
4. The rule changes: VPS, gateway and consumers are all excluded today.

## Not verified
Sizing and cost of the machine, the deployed gateway's version, and whether the chosen service tolerates being
recreated this way. The executor does not exist.
