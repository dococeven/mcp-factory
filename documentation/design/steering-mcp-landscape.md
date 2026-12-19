# MCP servers for steering agentic projects — landscape (checked 2026-12-19)

Companion to ADR-0017. This file records **facts that change**: who publishes an MCP server for each tool, how it is reached, and how mature it is. ADR-0017 records the **decisions** taken on top of these facts. Re-check every row before a Story relies on it ("Verify before you code", `CLAUDE.md`).

Everything below comes from the vendors' own documentation, release notes or changelogs, read on 2026-12-19. Vendor endpoints are public product addresses, not deployment addresses of this project (ADR-0009).

## Legend

- **Origin**: *vendor-hosted* (the vendor operates a remote server), *vendor-built-in* (the server ships inside the product we self-host), *vendor package* (the vendor publishes code we would run), *community* (published by a third party), *none*.
- **Maturity**: what the vendor says. "Not labelled" means the vendor gives no preview/beta/GA label.
- **Read-only control**: how to restrict the server to read tools, if the vendor offers it.

## Inventory

### Observability

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes |
|---|---|---|---|---|---|---|
| Grafana (incl. Loki, Prometheus data sources) | vendor package `grafana/mcp-grafana` (OSS, v2.7.0 on PyPI) | self-hosted; stdio or HTTP | Grafana service account token, RBAC per tool | `--disable-write` | Not labelled; actively released | Covers dashboards, Prometheus (PromQL), Loki (LogQL), alerting, incidents, Pyroscope. Needs Grafana ≥ 9.0. |
| Grafana Cloud | vendor-hosted, `https://mcp.grafana.com/mcp` | remote, Streamable HTTP | OAuth 2.1, user's own permissions | untick "Write access" **and** "Query any data source" on consent | Not labelled ("Tool areas" in public preview) | **Grafana Cloud only.** Does not apply to a self-managed Grafana. |
| Loki (standalone) | — | — | — | — | — | No separate server needed: Loki is reached through the Grafana server above. |
| Prometheus | community `pab1it0/prometheus-mcp-server` (v1.6.2, 2026-08-03, single maintainer) | stdio / HTTP / SSE | basic, bearer, mTLS | tools are query-only | Not labelled | No server from the Prometheus project itself. The Grafana server already queries Prometheus data sources. |
| Sentry | vendor-hosted `https://mcp.sentry.dev/mcp`; vendor package (Sentry CLI `sentry mcp`, stdio) | remote or stdio | OAuth (remote); CLI login (stdio) | scope by org/project in the URL; no read-only switch documented | Not labelled; official | Self-hosted Sentry only through the stdio CLI with `SENTRY_HOST`, so not reachable from Claude on the web. |
| Langfuse | vendor-built-in, `/api/public/mcp` on cloud or self-hosted instance | remote, Streamable HTTP | `Authorization: Bearer <secret key>` (org or project key) | **none server-side**: read and write tools on by default; vendor says `?toolsets=` is not a security control; restrict by key permissions and client allow-list | Not labelled; toolset names "no stability guarantees"; major update 2026-05-29 | Prompts, observations, scores, datasets, annotation queues, metrics. |
| Arize Phoenix | vendor-built-in, `/mcp` on the Phoenix instance (Phoenix ≥ 19.0.0) | remote, Streamable HTTP | built-in OAuth2 or API key as bearer | writes only where the deployment allows GraphQL mutations; read-only SQL/GraphQL tools | **Beta** | Default "code mode" exposes `execute` (sandboxed Python). Disable with `PHOENIX_ENABLE_MCP_SERVER=false`. |

### Secrets and access

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes |
|---|---|---|---|---|---|---|
| 1Password (secret values) | **none, by vendor policy** | — | — | — | — | 1Password states it "will not use MCP to expose raw credentials or secrets". |
| 1Password Environments MCP | vendor package, local, macOS/Linux, approval through the desktop app | local | desktop app (biometric) | returns variable **names** only, never values | Available (2026-07-30) | For a coding agent preparing project configuration. Not usable from Claude on the web. |
| 1Password SaaS Manager MCP | vendor | remote | SaaS Manager subscription | read-only metadata | Available (2025-07-16) | Organisation SaaS inventory; out of scope here. |
| Cloudflare | vendor-hosted `https://mcp.cloudflare.com/mcp` (whole API via `search`/`execute`) plus product servers (docs, containers, browser, DEX, CASB) | remote | OAuth or API token as bearer | scope the API token to read permissions | Not labelled; official | `execute` runs arbitrary Cloudflare API calls within the token's rights. |

### Code and execution

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes |
|---|---|---|---|---|---|---|
| GitHub | vendor-hosted `https://api.githubcopilot.com/mcp/`; vendor package `github/github-mcp-server` | remote or local | OAuth or PAT | `X-MCP-Readonly: true` or `/readonly` path; `X-MCP-Toolsets`; `X-MCP-Lockdown` | **GA** (remote, 2025-09-04) | Available to all GitHub plans; some tools need a Copilot licence. |
| Docker Hub | vendor package `docker/hub-mcp` | **stdio only** | Docker Hub username + PAT | none documented; includes write tools (create repository, set Dockerfile) | Not labelled | Also installable through Docker Desktop's MCP Toolkit (local). |
| Kubernetes | community `containers/kubernetes-mcp-server` (written up by Red Hat developers) | stdio or in-cluster HTTP/SSE | kubeconfig or in-cluster service account | `--read-only`; a non-destructive mode | OpenShift support "developer preview"; full cluster control by default | No server from the Kubernetes project itself. |

### Steering

| Tool | Origin | Access | Auth | Read-only control | Maturity | Notes |
|---|---|---|---|---|---|---|
| OpenProject | vendor-built-in, `/mcp` on the instance | remote | OAuth2 with `mcp` scope, API token, external OIDC | none documented; tools follow the user's permissions | Introduced 17.2 (2026-03-11, read-only); write tools since 17.8 (2026-09-02) | **Enterprise add-on, Professional plan and higher.** Not in Community edition. 25 tools: work packages, comments, relations, time entries, projects, versions, users. Includes `delete_time_entry` and `delete_work_package_relation`. |
| Linear | vendor-hosted `https://mcp.linear.app/mcp` | remote, Streamable HTTP | OAuth 2.1 (DCR) or API key | `/mcp/readonly` path, or `read` scope only | Not labelled; official | |
| Todoist | vendor-hosted `https://ai.todoist.net/mcp`; package `@todoist/mcp` | remote, Streamable HTTP | OAuth | none documented | Not labelled; "official Todoist extension" | |
| Notion | vendor-hosted `https://mcp.notion.com/mcp` | remote, Streamable HTTP (SSE fallback) | OAuth; bearer MCP token on Business/Enterprise | none documented; acts with the user's rights | Actively maintained; the older local `notion-mcp-server` is "no longer actively maintained" | |
| Slack | vendor-hosted `https://mcp.slack.com/mcp` | remote, Streamable HTTP | confidential OAuth through a Slack app (Marketplace or internal app; no DCR) | none documented; scopes requested by the app | Announced 2026-02-17 | Workspace admin approval may be required. Write tools include sending messages. |

### Already decided

| Tool | Origin | Notes |
|---|---|---|
| Zotero | community only (for example `54yyyu/zotero-mcp`, `kujenga/zotero-mcp`); **no vendor server** | Built by this factory (Epic 1, ADR-0002, ADR-0014). |

## Sources (read 2026-12-19)

- Grafana MCP servers: https://grafana.com/docs/grafana-cloud/ai-tools/mcp-servers/ ; Cloud MCP: https://grafana.com/docs/grafana-cloud/ai-tools/mcp-servers/cloud-mcp/ ; `mcp-grafana` on PyPI: https://pypi.org/project/mcp-grafana
- Prometheus MCP (community): https://pypi.org/project/prometheus-mcp-server/ ; https://github.com/pab1it0/prometheus-mcp-server
- Sentry MCP: https://mcp.sentry.dev/ ; https://github.com/getsentry/sentry-mcp
- Langfuse MCP: https://langfuse.com/docs/api-and-data-platform/features/mcp-server ; https://langfuse.com/changelog/2026-05-29-mcp-update
- Phoenix MCP: https://www.arize.com/docs/phoenix/integrations/phoenix-mcp-server
- 1Password: https://1password.com/blog/where-mcp-fits-and-where-it-doesnt ; https://1password.com/blog/the-1password-environments-mcp-server-is-now-on-cursor-marketplace
- Cloudflare: https://developers.cloudflare.com/agents/model-context-protocol/cloudflare/servers-for-cloudflare/
- GitHub: https://raw.githubusercontent.com/github/github-mcp-server/main/docs/server-configuration.md ; https://github.blog/changelog/2025-09-04-remote-github-mcp-server-is-now-generally-available/
- Docker Hub MCP: https://docs.docker.com/docker-hub/mcp-server/
- Kubernetes MCP: https://developers.redhat.com/articles/2025/09/25/kubernetes-mcp-server-ai-powered-cluster-management
- OpenProject MCP: https://www.openproject.org/docs/system-admin-guide/integrations/mcp-server/ ; https://www.openproject.org/blog/openproject-17-2-0-release/ ; https://www.openproject.org/blog/openproject-17-8-release/
- Linear: https://linear.app/docs/mcp
- Todoist: https://raw.githubusercontent.com/Doist/todoist-mcp/main/README.md
- Notion: https://developers.notion.com/guides/mcp/get-started-with-mcp
- Slack: https://docs.slack.dev/ai/slack-mcp-server/ ; https://docs.slack.dev/changelog/2026/02/17/slack-mcp
- Zotero community servers: https://github.com/54yyyu/zotero-mcp ; https://github.com/kujenga/zotero-mcp

Not verified: repository activity metrics (stars, maintainers, last release) for the GitHub-hosted packages, because GitHub API access from the drafting session was limited to this repository. Check them in the Story that adopts a package.
