## Decisions
- One fixed rule (this workflow, push to `main`). Pull request runs are the untrusted case with a genuine token,
  `main` runs are the trusted case; no token has to be forged or carried between jobs.
- The permission is on a job of its own, so no other step can request a token. Fork pull requests skip the job.
- The token lives in memory, goes to containers on standard input and is verified without network.

## Risks
- The self-hosted runner mounts the Docker socket: whatever else runs on that machine could read the job's memory.
  The token expires in minutes and no service is configured to trust it beyond this test.
- Code on a same-repository branch runs with this permission before it is merged.
