# A persistent CAP instance on one machine

What it does: an agent reads a file or the metadata of a GitHub repository without ever holding a GitHub token.
You decide which repository, for how long and how many times. It can also keep a project's variables in custody and
start a program with them ([below](#variables-for-your-programs)): **synthetic values only for now**.

Needs Docker and Python 3.11 or later. Run from the repository root. On Windows use `py` where this guide says
`python`. An instance uses two Docker networks, the pilot three; on `all predefined address pools have been
fully subnetted`, remove networks you no longer use (`docker network ls`).

## Try it with synthetic data

```bash
python deploy/cap.py init --share-file ../cap-unseal-share
```

```bash
python deploy/cap.py grant --repository-id 1001 --hours 1
```

```bash
python deploy/cap.py read --task <id printed by grant> --repository-id 1001 --path README.md
```

To read issues instead of files, grant with `--issues`, then read with `--issues` (open issues) or `--issue N`.
On the pilot, the App needs
**Issues: Read-only** first.

On Windows, `deploy/pilot-session.ps1 -RepositoryId ID`, run by the owner with the share in the clipboard, unlocks
the pilot, grants an issue task, puts the request for the agent in the clipboard and locks it again on Enter.

`python deploy/mcp.py` serves those reads to an agent as MCP tools over stdio (`--name` picks the instance,
`pilot` by default). The owner still unlocks and grants; no tool does either. For Claude Code, on the machine
that holds the instance:

```bash
claude mcp add cap -- python /path/to/checkout/deploy/mcp.py
```

### Standing delegation (synthetic values only)

`grant ... --days N --per-day M` lasts up to 90 days and allows M requests in any 24 hours, until `revoke`. It
follows the machine's clock. The pilot refuses it, and the instance with real secrets must not use it: its
document asks for the shortest useful time.

### Declared actions on the service's host (synthetic values only)

`deploy/executor.py --config FILE run NAME` runs one command the owner declared, with the secrets its task
delivers, and prints only `done`, `failed` or `refused`. See the file's own description for the format. It uses
the remote client's identity, so whoever administers that host can read what it receives.

`deploy/door.py --config FILE --token-file FILE --listen 127.0.0.1:8600` offers those actions to an agent as two
MCP tools over HTTP, `list_actions` and `run_action`. Generate the token yourself (32 characters or more) and give
it to the agent's client, never in a chat. It speaks plain HTTP and accepts only loopback or private addresses.
An agent in the cloud also needs TLS and, for connectors that require it, OAuth in front; neither is built.

To a client on another machine, without a listener or a token, the SSH login is the authentication:

```bash
claude mcp add cap-vps -- ssh -T -o BatchMode=yes -i KEY USER@HOST '~/cap-vps/venv/bin/python' -B '~/cap-app/deploy/door.py' --config '~/cap-vps/actions.json' --stdio
```

```bash
claude mcp add --transport http cap-actions http://127.0.0.1:8600/mcp --header "Authorization: Bearer TOKEN"
```

For a Kubernetes service, the declared command can be `deploy/k8s_secret.py`: it stores the delivered values in a
Secret kept for CAP, on kubectl's standard input, and restarts the deployment. The cluster then holds those values,
like any Secret. Tried with a toy service and synthetic values (`docs/security/vps-evidence.md`); never with a real service.

### The owner's script for the VPS

`deploy/vps-owner.ps1` (owner only, `docs/security/vps-real-secrets.md`) sends this checkout to the VPS, creates the
instance, asks for the two values, declares the action and hands over the unseal share. `-Unlock` after a reboot,
`-Set NAME` to store a value copied to the clipboard, `-Backup` to bring a backup to the PC,
`-Upgrade` to run newer code on it (take a `-Backup` first),
`-Reset` to destroy it.

## Daily use

- `start --share-file F` after a reboot: the key store always comes back sealed.
- `stop`, `revoke <task>`.
- A task lasts at most 24 hours. Its budget counts every request the policy admits, failed ones included.
- The broker renews its signing token. An instance left off for more than 32 days must be re-created.
- Certificates last 365 days; after that, re-create the instance.

## Variables for your programs

**Synthetic values, except** the owner's use described in
[local real secrets](../docs/security/local-real-secrets.md), within its scope and end date.

Store each value once. It is asked for without echo, or read from standard input, never taken as an argument:

```bash
python deploy/cap.py secret set demo API_KEY
```

`secret list demo` shows names; `secret delete demo API_KEY` removes one. No command shows a value.

If the values are already in a `.env` file, store the names your manifest lists from it, without typing them:

```bash
python deploy/cap.py secret import --manifest cap.json --from ../my-project/.env
```

The file is only read, and other variables in it are ignored. Every line must be blank, a comment or a one-line
`NAME=value`: values that span lines and `NAME: value` are not supported, and any such line, listed or not, refuses
the file, as does a listed name that is missing, empty or has `$` outside single quotes. Nothing is then stored. Docker
Compose gives the variables of the shell precedence over its `.env`, so a delivered value wins over a leftover line.
A task lists at most 64 names.

In your project, list the names it needs in `cap.json`. The file holds no value and may be committed:

```json
{"project": "demo", "secrets": ["API_KEY"]}
```

Grant exactly those names, then start the program with them in its environment:

```bash
python deploy/cap.py grant --secrets-from cap.json --hours 1
```

```bash
python deploy/cap.py run --task TASK --manifest cap.json -- npm start
```

No `.env` file is written. A name outside the grant refuses the whole request. Each delivery records the task,
project and names, never the values.

What this does **not** protect against:

- **The program receives the value** and can print, store or send it. So can anyone who chose what that program does:
  do not let an agent pick the command you run with your secrets.
- Revoking a task stops later deliveries only. To take a delivered value back, change it where it was issued.
- `PATH`, `NODE_OPTIONS`, `LD_*`, `GIT_*` and similar names are refused: they change what runs.
- An instance created before this feature has no secret store; only `init` creates one.

### Docker Compose services, on Windows

`cap-up.ps1` does the whole round for services of a Compose project. Keep `cap.json` in the folder that holds the
CAP checkout (not in this repository), copy the unseal share, and from the project's directory:

```bash
powershell -ExecutionPolicy Bypass -File path\to\deploy\cap-up.ps1 SERVICE
```

It uses `compose/docker-compose.yml` and `.env` when present, recreates only the services named, and always ends by
stopping the instance, removing the share file and clearing the clipboard. It then resumes the CI runners it paused,
unless the instance could not be stopped: they stay paused until you stop it and run `docker unpause`. Turn off
anything that starts runners by itself first: the command only reports one that appears while it runs.
`cap-up-test.ps1` checks it against a disposable instance; CI does not run it.

## A client on another machine

CAP can stay on one machine and your programs run on another. **Synthetic values only.** The other machine needs
Python and two packages, not Docker:

```bash
python -m pip install PyJWT==2.15.0 cryptography==50.0.1
```

On the CAP machine, publish the broker on a **private** address (a VPN's `100.x`, your LAN, or `127.0.0.1` for an
SSH tunnel; public and wildcard addresses are refused), export the client's identity once and grant it the names:

```bash
python deploy/cap.py remote listen --address 100.64.0.2:8443
```

```bash
python deploy/cap.py remote export ../cap-remote-identity.json
```

```bash
python deploy/cap.py grant --secrets-from cap.json --remote
```

Carry the identity file to the other machine over a channel you trust, delete the copy left behind, and run there:

```bash
python deploy/cap_remote.py --identity ../cap-remote-identity.json --server 100.64.0.2:8443 --task TASK -- npm start
```

`remote close` removes the way in. `remote disable` refuses the identity from the next request on (a leaked
identity file) and `remote enable` accepts it again. Know before relying on it:

- **The identity file is a key.** Whoever has it and can reach the address receives what the remote tasks list, until
  the task ends. It is valid for 365 days and there is one per instance; to replace it, re-create the instance.
- The relay that publishes the port holds no key; TLS runs from the client to the broker.
- Keep the two clocks in step: a request signed more than a few seconds off is refused.
- `remote listen` again after a `restore`, and after a reboot if the private address comes up after Docker.

## In the browser

```bash
python deploy/ui.py
```

It prints two addresses on `127.0.0.1`: **operator** (create and revoke tasks, stop) and **viewer** (look and
simulate). Add `--name pilot` for the pilot. The instance must be started; the page never asks for the share, a key
or a backup and never shows file content. Ctrl+C closes it. Treat the operator address like a password.
An instance created before this page needs `backup`, `destroy --yes` and `restore` once to get its commands.

## Backup and recovery

```bash
python deploy/cap.py backup ../cap-backup.tar
```

```bash
python deploy/cap.py restore ../cap-backup.tar --share-file ../cap-unseal-share
```

- `backup` stops the instance. Start it again with `start`.
- Restore needs the backup **and** the share. Move the share to another device; without it the backup is useless
  and with both, anyone has the instance. The backup also holds the administrator and agent keys.
- A restore revokes every task of the backup, because the backup knows nothing of later revocations: grant again
  what you need (on the VPS, `vps-owner.ps1 -Renew`). `--keep-grants` keeps them: then revoke again what you revoked
  afterwards. Secrets deleted or changed after the backup come back either way.
- Lost share: nothing is recoverable. Create a new instance and a new GitHub App key.

## The pilot with a real GitHub App (owner only)

Read [the pilot's scope](../docs/security/pilot-real-use.md) first. It ends on 2027-06-30; after that the tool
refuses `init`, `start`, `grant` and `restore`. No agent runs these steps or sees the files.

1. Rehearse once with the synthetic steps above, then `destroy --yes` that instance.
2. At GitHub, Settings, Developer settings, GitHub Apps, New GitHub App: no webhook; repository permissions
   **Contents: Read-only** (Metadata is added by GitHub), **Issues: Read-only** if you want issues, and nothing
   else; "Only on this account".
3. Generate a private key and save the `.pem` outside the repository. Note the App ID.
4. Install the App with **Only select repositories** (one to three, none with secrets). The number at the end of
   the installation's page address is the installation ID.
5. Get each repository's numeric ID: `gh api repos/OWNER/NAME --jq .id`.
6. Enroll:

```bash
python deploy/cap.py --name pilot init --share-file ../cap-share --github-app --app-id APP --installation-id INST --key-file ../app.pem --repository ID=OWNER/NAME
```

7. Delete the `.pem` (custody holds it, not exportable) and move the share to another device.

`init` asks GitHub what the App can reach and removes the instance if it is more than the pilot allows. Then:

```bash
python deploy/cap.py --name pilot grant --repository-id ID --hours 1
```

```bash
python deploy/cap.py --name pilot read --task TASK --repository-id ID --path README.md
```

On Windows, to recreate the pilot with a new App key (it destroys the old instance, hands the new share to the
clipboard and keeps one issue task open until you press Enter):

```powershell
.\deploy\pilot-recreate.ps1 -AppId APP -InstallationId INST -Repository ID=OWNER/NAME
```

To end it: `python deploy/cap.py --name pilot destroy --yes`, and delete the App at GitHub.

## Short-lived tokens for your programs

On the emulator, or on a pilot created with `--token-delivery` (`docs/security/pilot-real-use.md`):

```bash
python deploy/cap.py --name pilot grant --repository-id ID --token contents:read --hours 8
```

```bash
python deploy/cap.py --name pilot token --task TASK --repository-id ID -- PROGRAM
```

The program finds `GITHUB_TOKEN`, valid for at most one hour. For `git`, so that each operation asks for a new token:

```bash
git -c credential.helper= -c "credential.helper=!py -B /path/to/deploy/cap.py --name pilot git-credential --task TASK --repository-id ID" pull
```

## Limits you accept

- **The agent must not have Docker or your user account.** Anyone who has them can read the volumes, take the
  administrator key and grant itself anything. On a single account this separation does not exist.
- A CI runner with the Docker socket on the same machine counts as such an agent. Keep the pilot stopped while
  one runs ([why](../docs/security/ci-job-identity.md)).
- One machine, one operator, one unseal share: no independent recovery (#9) and no production qualification (#29).
- One real content read through the pilot ([evidence](../docs/security/pilot-evidence.md)). Restart, backup, restore,
  revocation and a replaced App key were also run once. NOT_TESTED in general: macOS hosts, weeks of uptime, token renewal over
  days, a reboot of the host.

## A new project

On your computer, with the project's services running:

```powershell
py deploy\add_project.py ..\my-project
```

It stores the names in `.env` that look like secrets, keeps an encrypted copy, and empties them from the file only if
every container receives the same variables through CAP. To be warned when a secret is left in an environment file
(names only), scan once, then schedule it for every Monday:

```powershell
py deploy\env_watch.py ..
```

```powershell
py deploy\env_watch.py .. --report ..\cap-local\env-report.txt --install
```

In a new project's Compose file, `${NAME:?start with CAP}` makes it refuse to start without the value.
