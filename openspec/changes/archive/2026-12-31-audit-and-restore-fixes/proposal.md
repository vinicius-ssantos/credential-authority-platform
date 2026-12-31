## Why
An automated review (not independent or human) of 6220e8f found that no command advances the audit checkpoint, so a
rewritten delivery log goes unnoticed, and that a restore brings revoked tasks back with no warning.

## What Changes
The broker checks the last hash, owner commands advance the checkpoint after verifying it, and a restore revokes
every task unless `--keep-grants` is given.
