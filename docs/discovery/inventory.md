# M0-01 — Credential reference inventory

Status: static inventory accepted for M0-01; not a credential or privilege audit. Issue #2. Snapshot date: 2026-11-27. All 11 explicitly selected local repositories were scanned successfully at their recorded HEAD commits. This is not a credential or privilege audit.

## Method and reproducibility

From the CAP root, run the standard-library Python 3 scanner with the authorized local workspace and home roots:

```text
py -3 -B -m unittest discover -s tests -v
py -3 -B tools/inventory.py --workspace <workspace-root> --home <home-root>
openspec validate inventory-credential-references --strict
```

The scanner uses fixed marker strings and Git list-only matching against tracked commit objects in a fresh temporary bare repository with read-only object-store alternates. Source checkout attributes, index, local Git configuration and global/system overrides do not participate in matching. It never exports matched lines, values, filenames or filesystem roots. Common secret paths (.env*, key files, secrets/ and credentials/) and binary files are excluded. No repository is modified. Inventory JSON is structured by the adjacent schema; commit IDs identify the exact snapshots, not necessarily remote main or deployed code.

## Findings (file counts, not tokens)

| Project | GitHub | OAuth/OIDC | Service auth | Database | Cloud | AI | Telegram | Signing/TLS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| central-mcp-gateway | 24 | 25 | 78 | 2 | 2 | 0 | 9 | 1 |
| github-unified-mcp | 68 | 11 | 17 | 0 | 3 | 0 | 0 | 17 |
| mcp-code-runtime | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mcp-dev-workspace | 3 | 0 | 15 | 0 | 4 | 2 | 0 | 0 |
| ci-self-hosted-runner | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| certforge | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 0 |
| VagaDeck | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| jobHunterAgent | 2 | 0 | 0 | 0 | 0 | 0 | 5 | 0 |
| deploy-orchestrator-mcp | 1 | 4 | 21 | 6 | 0 | 0 | 0 | 6 |
| personal-platform-infra | 26 | 4 | 41 | 8 | 2 | 2 | 7 | 0 |
| git-authority-platform | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Counts are distinct matching files within each category. Categories overlap; references may occur in source, docs, tests, examples and workflows. Zero is not evidence of no credentials. The broad service_auth and signing_tls markers are intentionally heuristic and do not prove provider, key type or live binding.

## Priorities for follow-up

1. GitHub Unified MCP, Gateway, infra and runners: investigate native GitHub App issuance and OIDC in sandbox M0-03/M4/M7/M9. Do not infer PAT usage from marker counts.
2. Service auth and OAuth/OIDC: review typed operation boundaries, delegation and federation in M2/M3/M7.
3. CertForge/VagaDeck: assess dynamic database grants in M11.
4. JobHunterAgent: evaluate Telegram assisted rotation in M11.
5. Git Authority and runtime: zero/low counts do not reduce criticality; verify trust boundary and exact operation authority in M8/M9.

## Coverage and unknowns

Not inspected: live secret values, local untracked files, process environment, Docker runtime configuration, provider permission metadata, historical commits, remote freshness, dynamic aliases, key custody and actual token usage/expiry. Secret scanning is deliberately out of scope and planned for M10. The initial report cannot certify safety, scope sufficiency or rotation eligibility. No production credential was generated, copied, rotated or revoked. The report is metadata only; keep it in this private repository.

## Acceptance evidence

Synthetic Git fixture verifies category counts, excluded secret paths, untracked exclusion and absence of fixture values and filenames from the serialized report. Missing/non-repository targets explicitly remain unavailable. Strict OpenSpec validation and exact commit evidence are recorded on the PR. Independent Codex review completed without findings at PR #31 head a53a7209461441157ca33712a14700b5ff1e2959; the reviewed change was integrated by 9f52da5185b9ec326ceaa5fcf52d4578682f8c6d. Both PR CI and post-merge CI passed. The original 11 recorded commits were rechecked with identical counts after attribute isolation. See m0-acceptance.md for traceability.
