# Commit-bound merge gate (M8-01)

An automated qualifier under the sole operator. **Its evidence is not independent or human review**, so the
independence criterion of #19 is not met.

## Use

Operator configuration, outside the protected repository:

```json
{"repository": "name-you-choose", "ref": "refs/heads/main", "public_key": "/path/qualifier.pub",
 "evidence_dir": "/path/evidence", "image": "image@sha256:...", "check": ["python3", "-m", "unittest"]}
```

The bare repository's `hooks/update`:

```sh
#!/bin/sh
exec python3 -B /path/tools/gate.py hook /path/gate.json "$@"
```

Qualify, then push:

```bash
python3 tools/gate.py qualify --config gate.json --repository repo.git --head <40-hex commit> --key qualifier.key
```

## Rollback

- A bad change: revert with a new commit and qualify it. The branch never moves backwards.
- The gate itself: remove `hooks/update`. No other state changes.

## Limitations

- The candidate's own tests decide the result; a commit that weakens them passes.
- The hook binds pushes only. Write access to the repository's files, hook, configuration or key bypasses it.
- The key must be unreadable to whoever authors commits. That separation of accounts is the operator's and is NOT_TESTED.
- Not GitHub: nothing here protects a github.com branch. Submodules are refused.
