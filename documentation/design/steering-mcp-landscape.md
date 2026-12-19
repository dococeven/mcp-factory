# MCP servers for steering agentic projects — landscape (checked 2026-12-19)

Companion to ADR-0017. This file records **facts that change**: who publishes an MCP server for each tool, how it is reached, and how mature it is. ADR-0017 records the **decisions** taken on top of these facts. Re-check every row before a Story relies on it ("Verify before you code", `CLAUDE.md`).

Vendor rows come from the vendors' own documentation, release notes or changelogs. Community rows (Prometheus, Kubernetes, Zotero) come from the package's own registry page or repository README, named below by identifier; they are not vendor statements. Per the repository's link rule, only vendor documentation sites are linked; endpoints, package registries and repositories are named, not linked.

Each row carries its own check date in the **Checked** column. A Story that re-checks one row updates that row's date only.

## Legend

- **Origin**: *vendor-hosted* (the vendor operates a remote server), *vendor-built-in* (the server ships inside the product we self-host), *vendor package* (the vendor publishes code we would run), *community* (published by a third party), *none*.
- **Maturity**: what the vendor says. "Not labelled" means the vendor gives no preview/beta/GA label.
- **Read-only control**: how to restrict the server to read tools, if the vendor offers it.

## Inventory

### Observability

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes | Checked |
|---|---|---|---|---|---|---|---|
| Grafana (incl. Loki, Prometheus data sources) | vendor package `grafana/mcp-grafana` (OSS, v2.7.0 on PyPI) | self-hosted; stdio or HTTP | Grafana service account token, RBAC per tool | `--disable-write` | Not labelled; actively released | Covers dashboards, Prometheus (PromQL), Loki (LogQL), alerting, incidents, Pyroscope. Needs Grafana ≥ 9.0. | 2026-12-19 |
| Grafana Cloud | vendor-hosted, (endpoint in vendor documentation) | remote, Streamable HTTP | OAuth 2.1, user's own permissions | untick "Write access" **and** "Query any data source" on consent | Not labelled ("Tool areas" in public preview) | **Grafana Cloud only.** Does not apply to a self-managed Grafana. | 2026-12-19 |
| Loki (standalone) | — | — | — | — | — | No separate server needed: Loki is reached through the Grafana server above. | 2026-12-19 |
| Prometheus | community `pab1it0/prometheus-mcp-server` (v1.6.2, 2026-08-03, single maintainer) | stdio / HTTP / SSE | basic, bearer, mTLS | tools are query-only | Not labelled | No server from the Prometheus project itself. The Grafana server already queries Prometheus data sources. | 2026-12-19 |
| Sentry | vendor-hosted (endpoint in vendor documentation); vendor package (Sentry CLI `sentry mcp`, stdio) | remote or stdio | OAuth (remote); CLI login (stdio) | scope by org/project in the URL; no read-only switch documented | Not labelled; official | Self-hosted Sentry only through the stdio CLI with `SENTRY_HOST`, so not reachable from Claude on the web. | 2026-12-19 |
| Langfuse | vendor-built-in, `/api/public/mcp` on cloud or self-hosted instance | remote, Streamable HTTP | `Authorization: Bearer <secret key>` (org or project key) | **none server-side**: read and write tools on by default; vendor says `?toolsets=` is not a security control; restrict by key permissions and client allow-list | Not labelled; toolset names "no stability guarantees"; major update 2026-05-29 | Prompts, observations, scores, datasets, annotation queues, metrics. | 2026-12-19 |
| Arize Phoenix | vendor-built-in, `/mcp` on the Phoenix instance (Phoenix ≥ 19.0.0) | remote, Streamable HTTP | built-in OAuth2 or API key as bearer | writes only where the deployment allows GraphQL mutations; read-only SQL/GraphQL tools | **Beta** | Default "code mode" exposes `execute` (sandboxed Python). Disable with `PHOENIX_ENABLE_MCP_SERVER=false`. | 2026-12-19 |

### Secrets and access

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes | Checked |
|---|---|---|---|---|---|---|---|
| 1Password (secret values) | **none, by vendor policy** | — | — | — | — | 1Password states it "will not use MCP to expose raw credentials or secrets". | 2026-12-19 |
| 1Password Environments MCP | vendor package, local, macOS/Linux, approval through the desktop app | local | desktop app (biometric) | returns variable **names** only, never values | Available (2026-07-30) | For a coding agent preparing project configuration. Not usable from Claude on the web. | 2026-12-19 |
| 1Password SaaS Manager MCP | vendor | remote | SaaS Manager subscription | read-only metadata | Available (2025-07-16) | Organisation SaaS inventory; out of scope here. | 2026-12-19 |
| Cloudflare | vendor-hosted (endpoint in vendor documentation) (whole API via `search`/`execute`) plus product servers (docs, containers, browser, DEX, CASB) | remote | OAuth or API token as bearer | scope the API token to read permissions | Not labelled; official | `execute` runs arbitrary Cloudflare API calls within the token's rights. | 2026-12-19 |

### Code and execution

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes | Checked |
|---|---|---|---|---|---|---|---|
| GitHub | vendor-hosted (endpoint in vendor documentation); vendor package `github/github-mcp-server` | remote or local | OAuth or PAT | `X-MCP-Readonly: true` or `/readonly` path; `X-MCP-Toolsets`; `X-MCP-Lockdown` | **GA** (remote, 2025-09-04) | Available to all GitHub plans; some tools need a Copilot licence. | 2026-12-19 |
| Docker Hub | vendor package `docker/hub-mcp` | **stdio only** | Docker Hub username + PAT | none documented; includes write tools (create repository, set Dockerfile) | Not labelled | Also installable through Docker Desktop's MCP Toolkit (local). | 2026-12-19 |
| Kubernetes | community `containers/kubernetes-mcp-server` (written up by Red Hat developers) | stdio or in-cluster HTTP/SSE | kubeconfig or in-cluster service account | `--read-only`; a non-destructive mode | OpenShift support "developer preview"; full cluster control by default | No server from the Kubernetes project itself. | 2026-12-19 |

### Steering

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes | Checked |
|---|---|---|---|---|---|---|---|
| OpenProject | vendor-built-in, `/mcp` on the instance | remote | OAuth2 with `mcp` scope, API token, external OIDC | none documented; tools follow the user's permissions | Introduced 17.2 (2026-03-11, read-only); write tools since 17.8 (2026-09-02) | **Enterprise add-on, Professional plan and higher.** Not in Community edition. 25 tools: work packages, comments, relations, time entries, projects, versions, users. Includes `delete_time_entry` and `delete_work_package_relation`. | 2026-12-19 |
| Linear | vendor-hosted (endpoint in vendor documentation) | remote, Streamable HTTP | OAuth 2.1 (DCR) or API key | `/mcp/readonly` path, or `read` scope only | Not labelled; official | | 2026-12-19 |
| Todoist | vendor-hosted (endpoint in vendor documentation); package `@todoist/mcp` | remote, Streamable HTTP | OAuth | none documented | Not labelled; "official Todoist extension" | | 2026-12-19 |
| Notion | vendor-hosted (endpoint in vendor documentation) | remote, Streamable HTTP (SSE fallback) | OAuth; bearer MCP token on Business/Enterprise | none documented; acts with the user's rights | Actively maintained; the older local `notion-mcp-server` is "no longer actively maintained" | | 2026-12-19 |
| Slack | vendor-hosted (endpoint in vendor documentation) | remote, Streamable HTTP | confidential OAuth through a Slack app (Marketplace or internal app; no DCR) | none documented; scopes requested by the app | Announced 2026-02-17 | Workspace admin approval may be required. Write tools include sending messages. | 2026-12-19 |

### Already decided

| Tool | Origin | Notes | Checked |
|---|---|---|---|
| Zotero | community only (for example `54yyyu/zotero-mcp`, `kujenga/zotero-mcp`); **no vendor server** | Built by this factory (Epic 1, ADR-0002, ADR-0014). | 2026-12-19 |

## Sources (read 2026-12-19)

Vendor documentation:

- Grafana MCP servers: https://grafana.com/docs/grafana-cloud/ai-tools/mcp-servers/ ; Cloud MCP: https://grafana.com/docs/grafana-cloud/ai-tools/mcp-servers/cloud-mcp/
- Sentry MCP: https://docs.sentry.io/product/sentry-mcp
- Langfuse MCP: https://langfuse.com/docs/api-and-data-platform/features/mcp-server ; https://langfuse.com/changelog/2026-05-29-mcp-update
- Phoenix MCP: https://www.arize.com/docs/phoenix/integrations/phoenix-mcp-server
- 1Password: https://1password.com/blog/where-mcp-fits-and-where-it-doesnt ; https://1password.com/blog/the-1password-environments-mcp-server-is-now-on-cursor-marketplace
- Cloudflare: https://developers.cloudflare.com/agents/model-context-protocol/cloudflare/servers-for-cloudflare/
- GitHub: https://docs.github.com/en/copilot/how-tos/provide-context/use-mcp-in-your-ide/configure-toolsets ; https://github.blog/changelog/2025-09-04-remote-github-mcp-server-is-now-generally-available/
- Docker Hub MCP: https://docs.docker.com/docker-hub/mcp-server/
- OpenProject MCP: https://www.openproject.org/docs/system-admin-guide/integrations/mcp-server/ ; https://www.openproject.org/blog/openproject-17-2-0-release/ ; https://www.openproject.org/blog/openproject-17-8-release/
- Linear: https://linear.app/docs/mcp
- Notion: https://developers.notion.com/guides/mcp/get-started-with-mcp
- Slack: https://docs.slack.dev/ai/slack-mcp-server/ ; https://docs.slack.dev/changelog/2026/02/17/slack-mcp

Named, not linked (package registries and repositories):

- Grafana: `mcp-grafana` package page on PyPI (version 2.7.0, `--disable-write` flag) and repository `grafana/mcp-grafana`.
- Sentry: repository `getsentry/sentry-mcp`.
- GitHub: `docs/server-configuration.md` in repository `github/github-mcp-server` (read-only header and path, toolsets, lockdown).
- Todoist: README of repository `Doist/todoist-mcp` (endpoint, package `@todoist/mcp`).
- Prometheus (community): `prometheus-mcp-server` package page on PyPI and repository `pab1it0/prometheus-mcp-server`.
- Kubernetes (community): repository `containers/kubernetes-mcp-server`, described in an article on Red Hat Developer (2025-09-25).
- Zotero (community): repositories `54yyyu/zotero-mcp` and `kujenga/zotero-mcp`.

Not verified: repository activity metrics (stars, maintainers, last release) for the GitHub-hosted packages, because GitHub API access from the drafting session was limited to this repository. Check them in the Story that adopts a package.
