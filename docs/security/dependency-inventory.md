# Dependency inventory and scan

Part of M15-01 (#29). Run with Docker and network access to api.osv.dev; only package names and versions are sent:

    python3 -B tools/sbom.py sbom-out

It writes `sbom.cdx.json` (CycloneDX) and `findings.json`.

## Scan of 2026-12-28

With OpenBao 2.7.4, these passed in a disposable container: `lab/run.py` 162, `deploy/selftest.py` 21,
`lab/workspace.py` 18, `lab/jobs.py` 28 and `lab/postgres.py` 45 checks, no failures.

183 components from the three pinned images and both lockfiles. 23 packages have 150 advisory ids in OSV. Severity
and reachability were **not** assessed, so this does not show that no critical finding is open.

| Where | Packages with a listed fix | State |
|---|---|---|
| OpenBao image 2.7.2 | busybox, openssl, zlib | replaced by 2.7.4: openssl and zlib gone, busybox remains |
| OpenBao image 2.7.4 | busybox (4 ids) | open: the current upstream image does not carry the fix |
| PostgreSQL 17 image (lab only) | busybox (4), krb5 (1) | open: the current `17-alpine` tag is the pinned digest |
| `package-lock.json` | tar (22 ids) | open: transitive development dependency, unused by validation |
| Python base image (Debian 13) | none listed | open without a listed fix; the current `3.13-slim` tag is the pinned digest |

Not inventoried: software built from source inside the images (CPython, PostgreSQL and their vendored code), Go
modules inside the OpenBao binary (OSV versions of that module do not order against its release tags), GitHub
Actions, and the host, Docker and the runner.

## Updating an existing instance

`start` reuses the existing containers, so an instance created before keeps OpenBao 2.7.2. To move it: `backup`,
`destroy --yes`, then `restore` with the new code. Rehearsed once with synthetic data: a task revoked before the
backup stayed denied and a new task read. NOT_TESTED with the real App.
