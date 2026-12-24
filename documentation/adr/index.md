# Architecture Decision Records — Index

One file per ADR. New ADRs: copy `documentation/templates/TEMPLATE_adr.md`, take the next zero-padded number (current max: 0018 → next 0019), add a row here in the same PR. Reserved by a pending pull request, do not reuse: 0016 (documentation site).

Number 0000 is the owner's founding rule on the language and is the only exception to the numbering.

Never renumber an existing ADR: code, tests and review instructions cite them by number. A decision that changes is recorded as a new ADR that supersedes the old one.

| # | Title | Status | File |
|---|---|---|---|
| 0000 | All code is written in Python | active | [`0000-python-only.md`](0000-python-only.md) |
| 0001 | ADRs are per-file, numbered, and written in English | active | [`0001-adrs-per-file-in-english.md`](0001-adrs-per-file-in-english.md) |
| 0002 | Connectors are remote MCP servers over the vendor's official API only | active | [`0002-remote-servers-official-vendor-api-only.md`](0002-remote-servers-official-vendor-api-only.md) |
| 0003 | Self-hosted containers behind an outbound tunnel | superseded by 0015 | [`0003-self-hosted-behind-outbound-tunnel.md`](0003-self-hosted-behind-outbound-tunnel.md) |
| 0004 | Authentication is mandatory and pluggable | active | [`0004-mandatory-pluggable-authentication.md`](0004-mandatory-pluggable-authentication.md) |
| 0005 | Every connector is read-only first and never deletes | active | [`0005-read-only-first-never-delete.md`](0005-read-only-first-never-delete.md) |
| 0006 | Minimal pinned dependencies and no release automation | active | [`0006-minimal-pinned-dependencies.md`](0006-minimal-pinned-dependencies.md) |
| 0007 | No silent fallback | active | [`0007-no-silent-fallback.md`](0007-no-silent-fallback.md) |
| 0008 | Structured logging without secrets or library content | active | [`0008-structured-logging.md`](0008-structured-logging.md) |
| 0009 | Public repository hygiene | active | [`0009-public-repository-hygiene.md`](0009-public-repository-hygiene.md) |
| 0010 | Story-driven development process with gated reviews | active | [`0010-story-driven-process.md`](0010-story-driven-process.md) |
| 0011 | OpenProject is the orchestrator; this repository holds identifiers only | active | [`0011-openproject-orchestrator-identifiers-only.md`](0011-openproject-orchestrator-identifiers-only.md) |
| 0012 | The expert committee is the default review channel; sessions stay private | active | [`0012-expert-committee-reviews.md`](0012-expert-committee-reviews.md) |
| 0013 | The full observability chain is mandatory: no run without it | active | [`0013-observability-chain-fail-closed.md`](0013-observability-chain-fail-closed.md) |
| 0014 | A factory: one shared core, one package and one container per connector | active | [`0014-factory-core-and-connectors.md`](0014-factory-core-and-connectors.md) |
| 0015 | Connectors run on the owner's Kubernetes cluster, in an isolated namespace | active | [`0015-cluster-deployment-isolated-namespace.md`](0015-cluster-deployment-isolated-namespace.md) |
| 0017 | Which MCP servers steer the owner's agentic projects, and where each one comes from | draft | [`0017-steering-mcp-sourcing-policy.md`](0017-steering-mcp-sourcing-policy.md) |
| 0018 | Tool inputs use Pydantic; libraries brought by the official SDKs are declared | active | [`0018-pydantic-for-tool-inputs.md`](0018-pydantic-for-tool-inputs.md) |
