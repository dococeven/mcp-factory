# ADR-0017 — Which MCP servers steer the owner's agentic projects, and where each one comes from

**Status**: `draft`
**Date**: 2026-12-19
**Introduced by**: framing note, no Story yet (the owner attaches one or labels the PR `docs`)
**Supersedes**: none

---

## Context

The owner runs several agentic projects and wants Claude to help steer them: read the observability chain, look at code and CI, follow the backlog, and keep secrets out of reach. Zotero (built by this factory) and Cloudflare are already in use. The question is which MCP servers to add for observability, secrets, code and execution, and steering, and where each server should come from.

The factory's rules already constrain the answer. ADR-0002 rejects community MCP packages for the connectors the factory builds, after a widely used community package was compromised through its release pipeline. ADR-0004 makes authentication mandatory. ADR-0005 makes every connector read-only first and forbids deletion. ADR-0011 makes OpenProject the single orchestrator and keeps its address and credential away from this repository and from the coding agent's shell. ADR-0013 makes the self-hosted chain (OpenTelemetry, collector, Loki, Grafana) the single place where systems are supervised. Claude reaches custom connectors from Anthropic's cloud, so any server that Claude on the web or on mobile uses must be reachable from the internet behind authentication.

The market moved since the factory was designed: most vendors now operate their own remote MCP server, some ship one inside a product the owner self-hosts, and a few have none. The dated inventory is in `documentation/design/steering-mcp-landscape.md`; this ADR records the decisions taken on top of it.

## Decision

### 1. Sourcing order

For each tool, the source of its MCP server is chosen in this order. The first source that exists **and serves the owner's instance of the tool** is used; a source that cannot reach that instance (for example the Grafana Cloud server for a self-managed Grafana) does not take precedence:

1. **Vendor-hosted remote server** (operated by the vendor, official endpoint): added in Claude as a connector, with OAuth where offered, and the narrowest read-only scope the vendor provides. Nothing is deployed and nothing enters this repository.
2. **Vendor-built-in server** (shipped inside a product the owner self-hosts, such as OpenProject or Langfuse): enabled on that product, exposed only on its MCP path, behind the product's own authentication, with a dedicated least-privilege account or key.
3. **Vendor-published package** that must be run by the owner (such as `grafana/mcp-grafana`): deployed like a connector (ADR-0015 namespace and invariants, image pinned by digest, read-only flags on), through a Story with a plan dossier and a committee review, because it is a new dependency in the owner's infrastructure (ADR-0006).
4. **No vendor server**: a factory connector (ADR-0014), one Epic.

A community MCP server is never used, at any step.

### 2. Classification of the candidate tools

| Family | Tool | Decision | Source | Restriction |
|---|---|---|---|---|
| Observability | Grafana, with Loki and Prometheus as data sources | **Adopt, wave 1** | 3, vendor package `mcp-grafana`, deployed on the cluster (owner's decision 2026-12-19) so that Claude on the web reaches it; the Grafana Cloud server does not serve a self-managed Grafana | `--disable-write`; Grafana service account with Viewer role on the data sources needed |
| Observability | Prometheus (direct) | **Not adopted** | only a community server exists | reached through the Grafana server |
| Observability | Loki (direct) | **Not adopted** | no separate server needed | reached through the Grafana server |
| Observability | LLM tracing: Langfuse | **Adopt, wave 1** (owner's decision 2026-12-19) | 2, vendor-built-in | project key with the narrowest permissions; client allow-list of read tools, because Langfuse has no server-side read-only mode |
| Observability | LLM tracing: Arize Phoenix | **Not adopted** | — | Langfuse chosen; Phoenix's server is beta and exposes code-mode `execute` |
| Observability | Sentry | **Wave 2** | 1 if Sentry SaaS; self-hosted Sentry is stdio-only, so not reachable from Claude on the web | org/project-scoped URL |
| Secrets | 1Password | **No MCP for secret values**, ever | — (1Password itself refuses to expose secrets through MCP) | secrets injected at deploy time by `op` on the owner's side; the Environments MCP (names only, local) may be used by a local coding agent |
| Secrets/edge | Cloudflare | **Keep** (already used); **wave 1** | 1, vendor-hosted | API token with read permissions only, unless a Story asks for more |
| Code | GitHub | **Adopt, wave 1** | 1, vendor-hosted, GA | `/readonly` path or `X-MCP-Readonly: true`; toolsets limited to repos, issues, pull requests, actions |
| Execution | Docker Hub | **Not adopted** | stdio-only vendor package with write tools | — |
| Execution | Kubernetes | **Wave 2** | 4, factory connector (only a community server exists) | read-only, namespace-scoped, never cluster-admin; ADR-0015 forbids connector egress to the cluster API, so this connector needs its own ADR |
| Steering | OpenProject | **Adopt, wave 1, read-only** | 4, factory connector over APIv3 (owner's decision 2026-12-19: the instance has no Enterprise add-on, so the built-in server is unavailable) | read tools only; a dedicated read-only OpenProject account, distinct from the governance tooling's; state changes stay with the governance tooling (ADR-0011 invariant 3) |
| Steering | Linear | **Not adopted** | — | a second orchestrator contradicts ADR-0011 |
| Steering | Todoist | **Wave 2**, personal tasks only | 1, vendor-hosted | never a substitute for OpenProject Stories |
| Steering | Notion | **Wave 2**, meeting notes and research only | 1, vendor-hosted | ADRs stay in this repository (ADR-0001) |
| Steering | Slack | **Wave 2** | 1, vendor-hosted, needs a Slack app and admin approval | read tools first; alerts reach Slack through Grafana alerting, which needs no MCP |

### 3. Adoption plan

Both waves are planned now (owner's decision 2026-12-19); wave 2 starts when wave 1 is deployed and passes its post-deploy smoke. Each line is one Story, or one Epic for a factory connector.

**Wave 1**, in this order:

1. **GitHub**: add the vendor-hosted connector in Claude, read-only path, limited toolsets. Nothing deployed.
2. **Cloudflare**: review the existing connector's token against invariant 3 (read permissions only). Nothing deployed.
3. **Zotero**: the factory's first Epic (core bootstrap and Zotero read-only tools), already planned; its core is reused by the OpenProject connector.
4. **Grafana**: deploy `mcp-grafana` on the cluster, behind authentication, with `--disable-write` and a Viewer service account. Gives Loki and Prometheus as well.
5. **OpenProject**: new factory Epic, read-only connector over APIv3 (projects, versions, work packages, relations, comments). Design doc under `documentation/connectors/openproject/`.
6. **Langfuse**: enable its built-in server, scoped key, client allow-list of read tools.

**Wave 2**, order to be confirmed at the end of wave 1:

7. **Kubernetes**: new factory Epic, read-only connector, with its own ADR for the cluster-API egress exception to ADR-0015.
8. **Sentry**: vendor-hosted connector, if the owner's projects report to Sentry SaaS.
9. **Slack**: Slack app, then vendor-hosted connector, read tools first.
10. **Notion** and **Todoist**: vendor-hosted connectors, for notes and personal tasks.

Prometheus and Loki need no Story of their own.

### 4. Scope of this ADR

This ADR decides sources and restrictions. It adds no dependency, deploys nothing and changes no code. Each adoption marked 2, 3 or 4 is its own Story, with plan dossier and committee review, before anything is enabled or deployed.

## Invariants

- **Invariant 1**: No community MCP server is connected to Claude or deployed for the owner's systems. A tool without a vendor server is served by a factory connector or not at all.
- **Invariant 2**: No MCP server returns a secret value. Secrets reach workloads by injection at deploy time, never through a tool result.
- **Invariant 3**: Every adopted MCP server is configured read-only first, with the narrowest control the vendor offers (read-only path or header, read scope, read-only flag, least-privilege account). A write scope is added only by a Story that asks for it (ADR-0005). Delete tools are excluded by client allow-list where the vendor exposes them (for example OpenProject's `delete_*` tools).
- **Invariant 4**: OpenProject stays the only orchestrator. An OpenProject MCP server, built-in or built here, is read-only; Story state changes go only through the governance tooling with verdict and evidence (ADR-0011).
- **Invariant 5**: Nothing in this repository names the owner's instances: no address of OpenProject, Grafana, Langfuse or any other self-hosted product, no account, no key (ADR-0009, ADR-0011). Vendor public endpoints may be cited from vendor documentation.
- **Invariant 6**: A self-hosted MCP server (sources 2 and 3) is reachable from the internet only on its MCP path, and an unauthenticated request to that path is refused; both are checked in the post-deploy smoke of the adopting Story. A source-3 server runs in the namespace dedicated to mcp-factory, under a default-deny NetworkPolicy that admits ingress only from the ingress controller, as non-root with a read-only root filesystem; the adopting Story's runbook checks each of these. If ADR-0015 is accepted, its isolation invariants apply in full and supersede this list.
- **Invariant 7**: Every row of the landscape file carries its own check date. A Story that relies on a row re-checks it against the source named for that row (vendor documentation for vendor rows; the package's registry page or repository for community rows) and updates that row's date only.

## Alternatives rejected

- **Use the community servers that fill the gaps (Prometheus, Kubernetes, Zotero)**: same supply-chain risk ADR-0002 rejected; the Grafana server already covers Prometheus, and the factory exists to fill the remaining gaps.
- **Build every server in the factory, including where the vendor operates one**: duplicates vendor work, lags behind vendor features, and moves the maintenance burden to the owner for no security gain over an official, OAuth-scoped endpoint.
- **Expose secrets to agents through an MCP server (1Password or a custom one)**: puts secret values in model context and in transcripts; the vendor itself refuses this design.
- **Adopt Linear or Notion as backlog or ADR store**: splits the portfolio across two orchestrators (ADR-0011) and moves ADRs out of the repository (ADR-0001).
- **Give Claude write access to OpenProject now**: bypasses the verdict-and-evidence discipline of the governance tooling.

## Consequences

- **Positive**: Claude can read the whole observability chain, the code and the backlog with official or factory-built read-only servers; wave 1 deploys three components (the Zotero and OpenProject connectors and the Grafana server); secrets never enter model context.
- **Negative**: Vendor-hosted servers are outside the owner's observability chain (ADR-0013 covers factory connectors only); their activity is visible only in each vendor's audit log. Langfuse offers no server-side read-only mode, so its restriction relies on key permissions and the client allow-list. OpenProject data read by the connector reaches Anthropic's cloud through Claude; the read-only account limits what it can see.
- **Neutral**: The inventory will age quickly; re-checking it is part of each adopting Story.

## Rollback

Disconnect the connector in Claude, revoke its OAuth grant or key, and remove the deployment if any. A change of policy (for example allowing a vetted community server) is a superseding ADR.

## Owner's decisions (2026-12-19)

1. OpenProject: no Enterprise add-on, so the factory builds a read-only OpenProject connector.
2. LLM tracing: Langfuse.
3. Grafana server: deployed on the cluster, reachable from Claude on the web.
4. Wave 1: GitHub, Cloudflare, Zotero, Grafana, OpenProject, Langfuse (Cloudflare and Zotero moved into wave 1 by the owner); wave 2 planned at the same time.

## References

- Landscape (dated facts): `documentation/design/steering-mcp-landscape.md`
- Related ADRs: ADR-0001, ADR-0002, ADR-0004, ADR-0005, ADR-0006, ADR-0009, ADR-0011, ADR-0013, ADR-0014, ADR-0015 (pending)
- Index: `documentation/adr/index.md`
