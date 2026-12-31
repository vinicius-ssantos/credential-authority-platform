# Credential Authority Platform (CAP)

Status: a synthetic lab, plus an instance in limited real use by its sole operator. Real values are allowed only as [AGENTS.md](AGENTS.md) and the documents under `docs/security/` say, within their scope and end dates. It is not qualified: no independent review or security qualification has happened (issue #29). Private, self-hosted, multi-project and multi-provider identity and credential governance for autonomous engineering. Providers remain authoritative issuers. Prefer federation and short-lived credentials; no universal master token.

MVP: isolated GitHub sandbox, verified workload identity, deterministic scoped policy, lifecycle, typed proxy, audit and independent recovery. Later: ecosystem integration, other providers, discovery, drift, recommendations and exception-oriented UI.

- [Synthetic lab: first executable slice](lab/README.md) (synthetic only; qualifies no milestone)
- [Real use on the owner's VPS, and its limits](docs/security/vps-real-secrets.md)
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Backlog](docs/backlog.md)
- [GitHub tracking](docs/github-tracking.md)
- [ADRs](docs/adr/README.md)
- [Threat model](docs/security/threat-model.md)
- [OpenSpec proposal](openspec/changes/archive/2026-12-25-bootstrap-cap-governance/proposal.md)
- [References](docs/references.md)

Admission is staged for a sole operator; accepted design directions are not evidence of tested controls.
