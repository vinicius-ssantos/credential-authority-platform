# GitHub sandbox run, 2026-12-25

Live run of `lab/sandbox.py` against a private sandbox GitHub App. Result: PASS, 14 of 14 checks, at commit
`257d3d8e6daf5026f854af88b1b62ec001ad94b6`, clean tree, on the owner's Windows x86_64 machine with Docker.

## Who did what

- Owner: created the App and its private key, installed it, supplied App and installation IDs.
- Agent, at the owner's request: created the two private repositories and started the command on the owner's
  machine. It passed the key file path and read the console output and the report; it did not open the key.

**Deviation:** the `prepare-github-sandbox-run` requirement says a live run is started by the owner, and its
design says no agent use. The runs did not satisfy the requirement as it stood then.

## Results by test ID

| ID | Live result |
|---|---|
| GH-01 | PASS: issued for one repository, scope and expiry accepted by the broker |
| GH-02 | PARTIAL: private file read returned non-empty typed content; the expected marker was not compared |
| GH-04 | PASS: local deny, and the provider denied the negative repository to a positive token |
| GH-05 | PARTIAL: the provider refused a write; local denial of typed writes was not exercised live |
| GH-09 | PASS: revocation acknowledged and a following read denied |
| GH-11 | PARTIAL: key export refused; invalid JWT not exercised live |
| GH-13 | PASS: no token, JWT or key material found in lab outputs, logs or audit |
| GH-03, GH-06, GH-07 | NOT RUN live (emulator only) |
| GH-08, GH-10 | NOT_TESTED |
| GH-12 | NOT RUN: deleting the key and App is the owner's step |

Not covered: TLS inside the lab, egress restricted to GitHub, anything about real use (stage 3). The App's
configured permissions were not inspected; the run shows only the behavior above.

## Later runs the same day

| Commit | Started by | Result |
|---|---|---|
| `a9152f1` | Owner | FAIL 13/14: the metadata read was served, the revocation acknowledged, and the single confirmation read was not denied, so the grant was reported `revocation_unconfirmed` |
| `9aad3d6` | Agent | No result: Docker had no free network address pool while CI ran the lab on the same host |
| `9aad3d6` | Agent, at the owner's request | PASS 14/14 |

The bounded confirmation read added after the failure was not triggered in the passing run (no diagnostic
line), so a provider propagation delay remains a hypothesis. On 2026-12-25 the owner asked for the requirement to allow a run started by an agent at their request. It takes
effect only when the owner merges that change, and it then accepts the last run above for task 2.1.
