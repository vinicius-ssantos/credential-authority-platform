## Why
The owner's aim is to stop keeping secrets in `.env` files. CAP could broker typed operations but could not give a
program the variables it needs.

## What Changes
- A secret store in custody: the owner writes and removes, the broker reads, no command shows a value.
- A `secrets.read` task over `project/NAME` pairs, and `cap.py run` to start a program with them.

## Capabilities
### New Capabilities
- `cap-secret-delivery`: what is delivered, to whom, and what is recorded.
