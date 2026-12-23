# Changelog

## Unreleased

- Framing note ADR-0017 (draft): sourcing order and read-only restrictions for the MCP servers used to steer agentic projects (Grafana with Loki and Prometheus, LLM tracing, GitHub, OpenProject, Cloudflare, 1Password, and others), with a dated vendor landscape in `documentation/design/steering-mcp-landscape.md`. Verified on 19 December 2026 from vendor documentation; community packages from their own registry pages and repositories. ADR number 0016 is reserved by pending work.
- Deployment target changed from the home NAS to the owner's Kubernetes cluster, in a dedicated network-isolated namespace (ADR-0015, supersedes ADR-0003). New draft runbook `deploy-cluster.md`; the NAS runbook is kept as `fallback-synology.md`. Not yet verified: NetworkPolicy enforcement on the cluster, ingress behaviour with Streamable HTTP, registry and image build location.
- Project reframed as **mcp-factory** (ADR-0014): shared `core/`, one package and one container per connector; Zotero is the first Epic. ADR-0002, 0003 and 0005 generalised to all connectors; Zotero design moved to `documentation/connectors/zotero/design.md`; factory design added.
- Initial specification, security notes, draft Synology deployment and Claude Code prompts.
- Verified on 12 December 2026: Zotero Web API search, paging, formats, endpoints, full-text and rate-limit behaviour; Claude custom connector authentication options; Tailscale Funnel requirements; Container Manager's DSM requirement.
- OpenProject as orchestrator with identifiers-only rule (ADR-0011), expert committee reviews (ADR-0012), mandatory fail-closed observability chain (ADR-0013); governance Make targets with output masking, `forbidden-strings` hook, guardrails G5 and G6, skills `create-story`, `story-advance`, `committee-review`.
- Not yet verified: the governance targets against the real private tooling (tested with stand-in scripts only); how the NAS reaches the collector; OpenTelemetry package names and versions.
- Project governance added: ADR-0001 to ADR-0010, story workflow, templates, PR guardrails (G1–G4), CI hygiene checks, CodeRabbit and pre-commit configuration, Claude Code settings, hook and skills.
- Not yet verified: the Claude Code hook and skill frontmatter against current Claude Code documentation; the guardrail workflow on a real pull request.
- Not yet verified: Funnel from a container on DSM; annotation items in the Zotero API; the end-to-end connection from Claude.
