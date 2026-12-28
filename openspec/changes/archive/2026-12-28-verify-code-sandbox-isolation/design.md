## Decisions
The sandbox keeps `network_mode=none`: credentials are used outside it and only results go in. Giving it a session
would let any code an agent writes use the grant. mcp-dev-workspace runs on the host and is declared trusted-only.
