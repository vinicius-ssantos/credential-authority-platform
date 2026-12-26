# Permission drift (M10-02)

Compares what the approved policy needs, what the provider granted and what the audit log shows was used.
It reads three files, has no network access and changes nothing.

```
python -B tools/drift.py --policy policy.json --audit audit.jsonl --observed installation.json
```

`installation.json` is the App installation object (`permissions`, `repository_selection`). To compare
repositories, add `repository_ids` with the list shown in the installation's settings page.

Exit status: 0 `in_sync`, 1 `drift`, 2 `incomplete` or no comparison.

## What is and is not observed

| Item | Source | Note |
|---|---|---|
| Permissions | installation object | GitHub does not report which of them a token exercised |
| All or selected repositories | installation object | |
| Selected repository list | operator | CAP does not issue an installation-wide token to discover it |
| Usage | CAP audit log | only operations CAP admitted |

## Verification

Unit tests cover excess, missing, all-repositories, unobserved and malformed cases. The sandbox rehearsal
collects the installation from the emulator and compares it with the lab's real policy and audit log.
Collection against real GitHub is NOT_TESTED: it needs the App key and the owner's request.
