## Why
The owner chose, as the first project to move (2026-12-29), one with 151 variables of which about 31 look secret.
Typing them is error-prone, three of them have lower-case letters and the task limit was 32.

## What Changes
- `secret import` stores the names a manifest lists, read from a `.env` file that is not changed.
- Variable names may have lower-case letters; a task may list 64.

## Capabilities
### Modified Capabilities
- `cap-secret-delivery`: storing from a file.
