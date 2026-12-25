## Why
A live sandbox run (M5, #15) reported `revocation_unconfirmed` for one operation: the provider acknowledged the
revocation and the broker checked for a denial only once.

## What Changes
Repeat the confirmation read for a bounded time; record observed status codes. Trust domains: broker, provider.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `cap-synthetic-slice`: adds bounded revocation confirmation.

## Impact
Synthetic lab and the sandbox report. A failing operation can take up to 6 s longer.
