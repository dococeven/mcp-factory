# mcp-factory

A factory for small, self-hosted remote MCP servers that let Claude use your own applications through each vendor's official API. One shared core for authentication, observability and deployment; one small package and one container per connector.

**Status: the shared core starts, authenticates and serves a test connector; nothing is deployed yet.** First real connector: Zotero.

## Why

- Use your applications from Claude on the web, desktop and mobile, as with a hosted connector.
- Keep each vendor credential on a machine you control.
- Depend on code you can read, not on a third-party package per application.
- Pay the security and operations cost once: every connector inherits mandatory authentication, a fail-closed observability chain, read-only-first tools and the same deployment.

## How it works

Claude connects over HTTPS to a public address served by your Kubernetes cluster's ingress. The ingress forwards to the connector's pod, which runs in a network-isolated namespace and talks to the vendor's API. Each connector exports its events over OpenTelemetry and refuses to run without a working observability chain.

## Connectors

| Connector | Status | Design |
|---|---|---|
| Zotero | first Epic, read-only tools | [`documentation/connectors/zotero/design.md`](documentation/connectors/zotero/design.md) |
| Cloudflare | Epic `CVN-N016-EB`, read-only tools, design draft | [`documentation/connectors/cloudflare/design.md`](documentation/connectors/cloudflare/design.md) |

## Documentation

- [`documentation/design/factory.md`](documentation/design/factory.md) — what the core provides, what a connector provides, contract tests, roadmap
- [`documentation/runbooks/deploy-cluster.md`](documentation/runbooks/deploy-cluster.md) — draft deployment on a Kubernetes cluster (a NAS fallback is described in `fallback-synology.md`)
- [`SECURITY.md`](SECURITY.md) — threat model and rules
- [`documentation/process/CLAUDE_CODE_SESSIONS.md`](documentation/process/CLAUDE_CODE_SESSIONS.md) — prompts for building this with Claude Code
- [`CLAUDE.md`](CLAUDE.md) — instructions for Claude Code in this repository, including the mandatory development process
- [`documentation/adr/index.md`](documentation/adr/index.md) — architecture decisions and their invariants
- [`documentation/process/STORY_WORKFLOW.md`](documentation/process/STORY_WORKFLOW.md) — how work moves from Story to deployment
- [`documentation/process/GOVERNANCE_TOOLING.md`](documentation/process/GOVERNANCE_TOOLING.md) — how the private tracker and review tooling connect to this public repository
- [`observability/README.md`](observability/README.md) — events and the mandatory observability chain
- [`documentation/process/GITHUB_SETUP.md`](documentation/process/GITHUB_SETUP.md) — repository settings to apply once

## Security

Connectors are reachable from the internet. Authentication is mandatory, and each connector starts with a credential that has read access only. Never commit a `.env` file. See [`SECURITY.md`](SECURITY.md).

## Licence

MIT. See [`LICENSE`](LICENSE).
