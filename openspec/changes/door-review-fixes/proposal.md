## Why
An automated review (another agent; not independent or human) at commit ed9bbf5 found that the owner script sends
any local commit to the VPS, that two Secrets can share one action name, and that the door reads a line of any size.

## What Changes
The owner script sends only commits that are in `main`, migration refuses a name held by another Secret, and the
door reads a bounded line.
