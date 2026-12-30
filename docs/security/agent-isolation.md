# Keeping the agent from values by control, not only by rule (#117)

Today the rule keeps the agent from the values. These are the paths that would let it read them anyway.

| Path | Why it reaches the values |
|---|---|
| Terminal on the owner's computer (Remote Desktop Commander) | has the SSH key of `deploy`, which has `sudo` without password; the backup file is there too |
| Hostinger connector | administers the VPS from the hosting side (console, passwords, snapshots) |
| Scripts the agent writes and the owner runs (`vps-owner.ps1`) | a changed script could send a value elsewhere |
| The self-hosted CI runner on the owner's computer | runs code from branches the agent pushes, as the owner's user or container |

Restricting the `deploy` account alone closes nothing: the agent reaches the key and the connector.

## Options
1. **Keep the rule** (today). The agent can still operate everything. The claim stays "does not look".
2. **Close the agent's paths.** The owner removes the two connectors from the agent, keeps the SSH key behind a
   passphrase, moves the backup off that computer, reviews the owner script before running it and keeps the runner
   from running unreviewed branches. The agent then works only through GitHub and no longer deploys or checks the
   VPS. A door the agent can reach (authenticated, on a private address) is needed for it to run actions.
3. **A machine for CAP the agent never administers.** The strongest; the owner declined the cost.

Option 2 is the only one that changes what the agent *can* do at no cost, and it takes away most of what the agent
does for the owner today. **The owner decides.** Until then the claim does not change.

NOT_TESTED: none of option 2 was tried. Container and k3s escapes were not examined.

## Owner decision, 2026-12-30
Option 1: keep the rule. The agent keeps its access; #117 is closed as not planned.
