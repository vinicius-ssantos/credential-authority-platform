# Stage 2: run against a private sandbox GitHub App

You create the App and its key in your browser and keep the key on your machine. You run the command yourself,
or ask an agent with access to your machine to run it; that agent passes the key's path and never opens the file. Never paste the key into a chat, an agent session, an issue or this repository. Creating the
App is your approval under stage 2 of `cap-independent-admission`.

## 1. Sandbox repositories

Create two **private** repositories with synthetic files only, each with a `README.md`:

- `cap-sandbox-positive`: the App will be installed here.
- `cap-sandbox-negative`: the App must **not** be installed here.

## 2. App

In GitHub: Settings, Developer settings, GitHub Apps, New GitHub App.

- Any name and homepage URL. Webhook: inactive.
- Repository permissions: **Contents: Read-only** (Metadata read is added by GitHub). Nothing else.
- Installable only on your account.

Then install it with **Only select repositories** and choose `cap-sandbox-positive`. Generate a private
key; the browser downloads a `.pem` file. Keep it outside any repository.

## 3. Identifiers (not secrets)

- App ID: on the App's General page.
- Installation ID: the number at the end of the installation's settings URL.
- Repository IDs:

```bash
gh api repos/OWNER/cap-sandbox-positive --jq .id
```

```bash
gh api repos/OWNER/cap-sandbox-negative --jq .id
```

## 4. Run

On your machine, from a clone of this repository, with Docker (x86_64; ARM is NOT_TESTED) and
Python 3.13 with pip. Rehearse first; it needs no GitHub access:

```bash
python3 -B lab/sandbox.py --rehearsal
```

```bash
python3 -B lab/sandbox.py \
  --app-id APP_ID --installation-id INSTALLATION_ID \
  --repository OWNER/cap-sandbox-positive --repository-id POSITIVE_ID \
  --negative-repository OWNER/cap-sandbox-negative --negative-repository-id NEGATIVE_ID \
  --key /path/outside/the/repo/app.private-key.pem \
  --report sandbox-report.json
```

The key is piped into a one-shot container, imported into a disposable OpenBao as non-exportable and
discarded with the lab. The report has no token, key or file content; it does name the commit, check
results and reasons.

## 5. Afterwards (revocation without CAP)

1. Delete the private key in the App's settings, and the `.pem` file on your machine.
2. Uninstall or delete the App if you are not going to run this again.

If a check named `INCIDENT_...` fails, or anything looks wrong, delete the key in the App's settings
first; that stops new tokens without depending on this code.

## What a PASS does and does not show

It shows issuance limited to one repository and read permission, a typed read, refusal of the other
repository and of a write, revocation confirmed by a denied read, and no export from custody. It does
not show expiry by elapsed time, behavior on provider timeouts, TLS inside the lab, restricted egress,
or anything about real use (stage 3).
