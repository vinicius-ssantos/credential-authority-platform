# Design

- Values reach kubectl on standard input, never in arguments; server-side apply leaves no copy in an annotation.
- Fields another manager owns are not forced, so the service needs a Secret of its own for CAP.
- The cluster stores the values; delivering without that needs a different mechanism and is not proposed.

## Not tested
Restart of real pods (the test machine cannot start them), a real service, the VPS.
