# Synthetic lab: first executable slice

A disposable, local run of the MVP path on synthetic data: verified workload identity, default-deny
policy, GitHub App style issuance, typed read proxy, hash-chained audit, containment and a recovery
drill. It is not a product, not production and not the acceptance of any milestone.

## Run

Requirements: Docker (Linux x86_64 containers), Python 3.13 with pip, and access to PyPI and
ghcr.io for the first pull.

```bash
python3 -B lab/run.py --report lab-report.json
```

The driver builds the image, creates two internal networks and throwaway volumes, runs every
scenario, removes everything it created and exits non-zero on any failed check. Nothing is published
to the host and no real credential is read or needed. The report records the commit and whether the
tree was dirty.

Running against a private sandbox GitHub App is a separate, owner-only step: see [SANDBOX.md](SANDBOX.md).

Identity is mTLS with a throwaway CA plus an assertion bound to the client certificate. A versioned
registry and the task policy are changed only through `cap.registry` with a separate administrator key.
Operations are listed in `docs/security/provider-capability-catalog.md`.

## Parts

| Container | Role | Networks |
|---|---|---|
| `client` | Synthetic workload holding its own identity key | ingress |
| `broker` | Verifies identity and policy, calls custody and provider, keeps the token | ingress, backend |
| `bao` | OpenBao 2.7.4 (digest pinned), non-dev, raft storage, transit signing key | backend |
| `provider` | Emulator of the GitHub App endpoints used; **not GitHub**. Absent in live sandbox runs | backend |

One-shot containers perform enrollment (`cap/bootstrap.py`) and operator recovery (`cap/recovery.py`).

## Flow

1. The workload signs a short-lived EdDSA assertion bound to the request body and a task ID.
2. The broker requires a client certificate and checks audit/state and registry currency, signature,
   audience, lifetime, certificate binding, enrolled identity and containment.
3. Policy allows only a listed operation on a listed repository for the delegated task, within budget.
4. Intent is written to the audit log, OpenBao signs the App JWT and the provider issues a token for
   exactly that repository and permission set.
5. The broker verifies the returned scope, reads, revokes and confirms that the token no longer reads.
   The caller receives the result, never a token.

## Custody backup and unseal

The broker's token signs with `cap-app` only, RSA PKCS#1 v1.5 over SHA-256; `cap-app-staging` exists and is
denied. The drill takes a raft snapshot with a token that can do nothing else, restores it into a second
node on a separate network the broker cannot reach, unseals it with the **original** share and checks that
the key still verifies. A truncated snapshot is refused.

A restore brings back the authority the snapshot held, the signer token included. Keep a restored node in
quarantine until revocations since the snapshot are replayed and compromised keys replaced; that
reconciliation is M2-03 and is NOT_TESTED. Losing the unseal share makes both node and backup unusable.

## Incident drill: signing key compromised

1. Contain the principal; the broker denies it.
2. With the broker stopped, the recovery identity records the compromise in a ledger kept apart from custody
   and broker state, rotates the key, retires the old version and replaces the public key at the provider.
3. A restore of a snapshot taken before the incident is judged `compromised_key_restored`. Missing or
   rolled-back ledger evidence also refuses. A snapshot taken afterwards is judged `key_current`.
4. Containment is released by the operator only; the broker cannot write it.

A verdict is evidence for the operator, never an automatic activation. Ledger and checkpoint belong to the
same operator and host: rolling both back together is not detected.

## Limits to read before trusting a green run

- The provider is an emulator written from the sandbox plan. Behavior of real GitHub is NOT_TESTED.
- Client-to-broker traffic uses mTLS and custody uses TLS, each with a CA created for one run. The
  emulator is plain HTTP on an internal network. Certificate revocation and rotation are NOT_TESTED.
- One person and one Docker daemon control every role, so no independence is demonstrated.
- OpenBao restricts the broker token to one signing path; it cannot restrict what bytes are signed.
  "Only App JWTs" is enforced by broker code.
- The audit chain has no signature or external anchor. Rewriting or truncating after the last operator
  checkpoint, together with a matching state file, goes undetected.
- Unauthenticated requests can grow the audit log; there is no rate limit.
- The single unseal share, the backup token and the backup sit in one lab volume. That is a drill
  convenience, not custody.
- Python was chosen for this lab; it does not decide the product stack in `docs/architecture.md`.

The full list of untested items is `NOT_TESTED` in `run.py` and is copied into every report.

## Gateway integration (#18)

With a checkout of central-mcp-gateway:

```bash
docker build -t cap-gateway-e2e:local <gateway checkout>
python3 -B lab/gateway_e2e.py --image cap-gateway-e2e:local --gateway <gateway checkout>
```

Not run by CI: the gateway is another repository.
