## Why
The owner approved the operator prototype (#27); #28 asks to implement it with role separation and metadata-only views.
## What Changes
- `deploy/ui.py`: a page on 127.0.0.1 over the existing instance operations, with operator and viewer tokens.
- `cap.deploy overview` and `simulate`: read-only commands over registry, audit and control volumes.
## Impact
No new authority: the same actions as `deploy/cap.py`, minus init, start, read, backup, restore and destroy.
