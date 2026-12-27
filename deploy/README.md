# A persistent CAP instance on one machine

What it does: an agent reads a file or the metadata of a GitHub repository without ever holding a GitHub token.
You decide which repository, for how long and how many times. What it does **not** do: deliver secrets or
environment variables to your programs.

Needs Docker and Python 3.11 or later. Run from the repository root.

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

## Daily use

- `start --share-file F` after a reboot: the key store always comes back sealed.
- `stop`, `revoke <task>`.
- A task lasts at most 24 hours. Its budget counts every request the policy admits, failed ones included.
- The broker renews its signing token. An instance left off for more than 32 days must be re-created.
- Certificates last 365 days; after that, re-create the instance.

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
- A restore brings back the policy of that moment: revoke again what you revoked afterwards.
- Lost share: nothing is recoverable. Create a new instance and a new GitHub App key.

## Real GitHub: not authorized yet

The repository rules allow synthetic credentials only until qualification (AGENTS.md). Using a real App key is
your decision to record there first. The command would be:

```bash
python deploy/cap.py init --share-file ../share --github-app --owner-accepts-unqualified-use --app-id N --installation-id N --key-file ../app.pem --repository ID=owner/name
```

Give the App read-only access (contents, metadata) to as few repositories as possible.

## Limits you accept

- **The agent must not have Docker or your user account.** Anyone who has them can read the volumes, take the
  administrator key and grant itself anything. On a single account this separation does not exist.
- One machine, one operator, one unseal share: no independent recovery (#9) and no production qualification (#29).
- NOT_TESTED: real GitHub from a persistent instance, Windows and macOS hosts, weeks of uptime, token renewal
  over days, a reboot of the host.
