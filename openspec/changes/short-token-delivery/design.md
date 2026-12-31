## Context

The broker's GitHub paths issue a token, use it and revoke it inside one request. `cap run` puts stored values in a
program's environment. The local `infra` and VPS instances were created with the emulator provider and hold no App
key; the only real App belongs to the read-only `pilot`, whose rule forbids writes and other consumers.

## Goals / Non-Goals

**Goals:** replace long-lived GitHub tokens of programs that can use a token for under an hour or ask again.
**Non-Goals:** other providers; classic tokens (user-owned Projects); services that read a token only at start and run
for longer than an hour; taking a delivered token back.

## Decisions

- **A separate operation, `token.issue`**, granted by name. Read tasks and `secrets.read` tasks cannot call it.
- **The task fixes repositories and permissions**, from a closed list in code: `contents:read`, `issues:read`, and,
  only after a later rule allows writes, `contents:write` and `pull_requests:write`. The request cannot widen them.
- **The broker checks the reply's scope and lifetime** as today, and revokes a token that does not match.
- **The broker does not keep the token.** Revoking the task stops new tokens; a delivered one works until it expires,
  at most one hour. Keeping it to revoke later would store live tokens and lose them on restart anyway.
- **Delivery is recorded before the answer**, with task, repositories, permissions and expiry, never the token. The
  lease ends as `expired_by_time`, never as `confirmed_revoked`.
- **Two ways to consume:** `cap run` sets `GITHUB_TOKEN` for a short command; a git credential helper asks for a new
  token whenever git needs one. Nothing writes the token to a file.
- **Budgets are per day**, as for standing delegations, so that a leaked client identity is bounded and visible.
- **Enrolling an App into an existing instance** is a new owner-only command: the key goes into custody, not
  exportable.

Alternative: fine-grained personal access tokens that expire in 90 days. It needs no code and keeps the principle, and
is the better choice while no program can renew a token. Alternative: a helper that writes tokens to a shared file for
long-running services; rejected, a token on disk outlives the control this adds.

## Risks / Trade-offs

- The program receives a credential. Whoever controls what it runs can copy it for up to an hour.
- A holder of the client identity and task id can obtain tokens until the task is revoked or the identity disabled.
- One App key in an instance that also holds every project's secrets widens what losing that instance means.

## Decisions taken

The owner asked to build it and to make it usable now. Real use: a pilot created with `init --token-delivery`, read
permissions only, owner-run; the rule takes effect only when the owner integrates it. Enrolling an App into an
existing instance was dropped: the custody root token is revoked at enrollment, so a new pilot is simpler and safer.
Still unmeasured: no program of the owner renews a token today.
