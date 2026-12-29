## Decisions
- A relay without volumes publishes the port; TLS is end to end, so the broker keeps no way out.
- Only loopback, RFC 1918 and 100.64/10 addresses. Reaching the machine is the private network's job.
- The identity is issued at enrollment, because the instance's CA key is discarded then. One per instance.
- The client verifies the broker's certificate against the instance's CA and its issued name, not the address.
- The pilot stays local.

## Risks
- A copied identity file works from anywhere that reaches the address, for what remote tasks list.
- The relay forwards unauthenticated connections to the broker's TLS; it limits how many at once.
