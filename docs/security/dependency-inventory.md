# Dependency inventory and scan

Part of M15-01 (#29). Run with Docker and network access to api.osv.dev; only package names and versions are sent:

    python3 -B tools/sbom.py sbom-out

It writes `sbom.cdx.json` (CycloneDX) and `findings.json`.

## Scan of 2026-12-28

The inventory totals below were produced with a clean checkout of `df72cdccc531a2b1e3c8b46c2cae6c77b3b01990`.
At the same commit, the self-hosted CI `lab` job passed. In a disposable container, on the same code before it was
committed (only this document changed afterwards), `lab/run.py` passed 162, `deploy/selftest.py` 21,
`lab/workspace.py` 18, `lab/jobs.py` 28 and `lab/postgres.py` 45 checks, and the backup-with-2.7.2,
restore-with-2.7.4 rehearsal below was run.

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

## Severity, from the same findings

Scores are what OSV publishes (its own record or the upstream CVE), computed for CVSS 3.x; they say nothing about
reachability in CAP. 150 ids: CVSS 3.x critical 4, high 20, medium 50, low 9; CVSS 4.0 labelled high 21, moderate 1,
unlabelled 42; no score 3. **The criterion "no open critical findings" is not met.**

| Critical by score | Where | Listed fix | Note |
|---|---|---|---|
| CVE-2026-155441 (krb5, 9.9) | PostgreSQL image, lab only | yes, not in the current image | CAP does not ship this image |
| CVE-2019-1010022 (glibc, 9.8) | broker base image | none | |
| CVE-2026-151128 (perl, 9.8) | broker base image | none | CAP code does not invoke Perl; that is not a proof |
| CVE-2026-151129 (perl, 9.1) | broker base image | none | same |

Accepting these, or changing the base image of the broker, is the owner's decision.

## Updating an existing instance

`start` reuses the existing containers, so an instance created before keeps OpenBao 2.7.2. To move it: `backup`,
`destroy --yes`, then `restore` with the new code. Rehearsed once with synthetic data on 2026-12-28 (code of `df72cdc`): a task revoked before the
backup stayed denied and a new task read. NOT_TESTED with the real App.
