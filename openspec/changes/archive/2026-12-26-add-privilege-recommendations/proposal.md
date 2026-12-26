## Why
M12-01 (#26). Grants only grow unless someone shows which were never used.

## What Changes
`tools/recommend.py` reads the committed policy history and the broker audit and suggests narrower grants per identity, with evidence.

## Capabilities
### New Capabilities
- `cap-privilege-intelligence`: evidence-backed reductions, never escalation.
### Modified Capabilities
None.

## Impact
Read only. No policy, broker or consumer change.
