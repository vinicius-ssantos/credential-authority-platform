# Reduce the owner's manual work (#118)

## Why
The owner types or pipes each value, unseals after every reboot and runs each backup.

## What Changes
- `deploy/vps-owner.ps1 -Set NAME` stores a value copied to the clipboard, in one command.
- The options for unseal and backup are written down for the owner to choose. Nothing about them changes here.

No rule change: the owner alone still handles values, the share and backups.
