## Decisions
- Standard library only, bound to loopback; no new service in the instance.
- Token in the URL fragment, sent as a header: it is not sent by navigation and another site cannot set it.
- Host and Origin checked against the listening address; strict Content-Security-Policy; no inline script.
- No start and no restore: both need the unseal share, which the page must never receive.
- Simulation runs the broker's policy function and records nothing.
