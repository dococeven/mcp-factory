# Cloudflare connector — design

Second connector of mcp-factory. Authentication of Claude's requests, configuration loading, observability, the MCP endpoint and upstream request discipline come from `core/` (see `documentation/design/factory.md`); this document covers only what is specific to Cloudflare.

Status: **draft**. Epic `CVN-N016-EB` (`wp#296`, issue #21); no Story yet. Facts marked **verified** were checked against Cloudflare's official documentation on 19 December 2026 (page modification dates are given in the references). Everything else must be checked by whoever implements it.

## 1. Goal and scope

Let Claude inspect the owner's Cloudflare accounts (zones, DNS, certificates, traffic, Workers) through a remote MCP server that the owner controls.

**Why not Cloudflare's official MCP servers.** Cloudflare runs its own managed remote MCP servers. ADR-0002 allows replacing a custom connector with a vetted official one. The owner decided against it for this vendor: running the connector in the factory sends every call through the owner's observability chain (ADR-0013), keeps the account credential inside the owner's isolated namespace (ADR-0015), and limits Claude to a small, audited set of read-only tools rather than the whole Cloudflare API.

- **Lot 1 (this specification):** read-only tools over zones, DNS records, certificates, zone traffic analytics and Workers.
- **Lot 2 (later, only on explicit request):** to be defined. Every write on this API changes production infrastructure (DNS, routing, security), so any write tool needs its own Epic, its own committee review and a separate token.

Out of scope, permanently: deleting anything (ADR-0005); purging cache; changing security settings in bulk; account membership and billing; creating or rolling API tokens.

## 2. Architecture

```
Claude (Anthropic servers)
   │  HTTPS, port 443
   ▼
Cluster ingress (TLS)
   │  HTTP, inside the isolated namespace
   ▼
mcp-cloudflare pod  ──HTTPS──▶  api.cloudflare.com
```

The only upstream host in the manifest is `api.cloudflare.com` (**verified**: the stable base URL of API v4 is `https://api.cloudflare.com/client/v4/`). The GraphQL Analytics API and the Workers telemetry API are served under the same base URL.

## 3. Cloudflare credential

**Recommended: one account-owned API token, read-only, dedicated to this connector.**

- **Two kinds of token (verified).** User tokens act on behalf of a user and inherit a subset of that user's permissions. Account-owned tokens act as service principals with their own permissions and are meant for integrations that should outlive a user. User tokens start with `cfut_`, account tokens with `cfat_`.
- **Header (verified).** `Authorization: Bearer <token>`. The legacy `X-Auth-Email` / `X-Auth-Key` global key must never be used: it cannot be restricted.
- **Restrictions to apply (verified that each exists):**
  - only **Read** permission groups (the dashboard has "Add all Read-only permissions", but pick the groups one by one, see the table below);
  - scope limited to the accounts and zones the owner wants Claude to see ("Specified Domains" is available for account tokens);
  - **client IP filtering** to the cluster's egress address (CIDR rules "Is in" / "Is not in"). The verify endpoint ignores IP filtering, so a successful verify does not prove the filter works;
  - **expiry**: tokens do not expire by default; choose 90 days or 1 year and record the rotation in the runbook.
- **Limits (verified).** Account tokens: 500 per account. User tokens: 50 per user. Creating an account token needs "API Token Provisioning" capability or Super Administrator. Some products do not accept account tokens (Page Rules, Registrar, Turnstile, Super Bot Fight Mode, Zero Trust Client Platform, Intel Data Platform). None of them is in lot 1.

Permission groups for lot 1 (names as on the permissions reference page, **verified**):

| Permission | Scope | Used by |
|---|---|---|
| Zone Read | zone | `cloudflare_list_zones`, `cloudflare_get_zone` |
| DNS Read | zone | `cloudflare_list_dns_records` |
| SSL and Certificates Read | zone | `cloudflare_list_certificates` |
| Analytics Read | zone | `cloudflare_get_zone_traffic` |
| Workers Scripts Read | account | `cloudflare_list_workers` |
| Workers Observability Read | account | `cloudflare_query_worker_logs` (if kept, see section 9) |

Not verified: which permission `GET /accounts` needs (the reference page does not say), and which permission the GraphQL endpoint checks per dataset. Check both with a real token in the feasibility Story, through the runbook (never an ad hoc script).

## 4. Configuration

Only the Cloudflare-specific keys. Authentication, observability and server keys are the core's.

| Variable | Purpose |
|---|---|
| `CLOUDFLARE_API_TOKEN_FILE` (or `CLOUDFLARE_API_TOKEN`) | The read-only token. Secret, from the namespace. |
| `CLOUDFLARE_ACCOUNT_ID` | Account the token belongs to. Required for account tokens and for account-scoped endpoints. Private: never committed, never logged. |
| `CLOUDFLARE_TOKEN_KIND` | `account` or `user`. No default (ADR-0007): it decides which verify endpoint is called. |

**Start-up check.** The server calls the verify endpoint matching the token kind (**verified**: `GET /accounts/{account_id}/tokens/verify` for account tokens; `GET /user/tokens/verify` only verifies user tokens). It refuses to start unless `success` is true and `result.status` is `active`. The documented response has no expiry field, so expiry cannot be checked this way. Log `event=upstream_credential_checked status=active kind=account`, never the token or the account id.

## 5. Cloudflare API facts

- **Envelope (verified from examples, not stated in prose).** `success`, `errors`, `messages`, `result`, and for lists `result_info` (`page`, `per_page`, `count`, `total_count`, `total_pages`). The client must check `success` and fail loudly on an unexpected shape (ADR-0007).
- **Paging (verified).** `page` and `per_page`. `/zones`, `/accounts` and certificate packs: `per_page` from 5 to 50, default 20. DNS records also accept cursor paging (`cursor`). The DNS `per_page` maximum was not readable on the page: use 100 until verified. The Workers scripts list has no paging.
- **Rate limits (verified).**
  - 1,200 requests per five minutes **per user**, counted across the dashboard, API keys and API tokens together. When exceeded, every call is refused for the next five minutes with HTTP 429.
  - Responses carry `Ratelimit` (remaining `r`, reset `t`) and `Ratelimit-Policy` (quota `q`, window `w`). `retry-after` appears only after the limit is exceeded.
  - Also 200 requests per second per IP. GraphQL: varies by query cost, at most 300 queries per five minutes per user.
  - **Consequence:** the connector shares its budget with the owner's own dashboard use. The client keeps its own budget well below the limit (proposal: 300 REST calls and 60 GraphQL queries per five minutes). It reads `Ratelimit` and stops before reaching zero, and treats a 429 as a five-minute outage of the tool, with a clear error.
- **Endpoints for lot 1 (verified).**

| Use | Method and path | Notes |
|---|---|---|
| List zones | `GET /zones` | Filters `name` (with `contains`, `starts_with`…), `status`, `type`, `account.id`. Listing across more than 500 accounts is refused. |
| Zone details | `GET /zones/{zone_id}` | Same fields as the list. `plan` and `permissions` are deprecated: do not use them. |
| DNS records | `GET /zones/{zone_id}/dns_records` | Filters `type`, `name`, `content`, `proxied`, `comment`, `tag`, `search`. Fields include `name`, `type`, `content`, `ttl`, `proxied`, `comment`, `tags`, `modified_on`. Generally available. |
| Certificate packs | `GET /zones/{zone_id}/ssl/certificate_packs` | Active packs by default; `status=all` for every status. Expiry is on `certificates[].expires_on`, not on the pack. |
| Traffic analytics | `POST /graphql` | One endpoint. Dataset `httpRequestsAdaptiveGroups` is available on every plan, including Free, with at least 31 days of data. Up to 10 zones per zone-scoped query. |
| Workers | `GET /accounts/{account_id}/workers/scripts` | **Deprecated** by Cloudflare; no replacement named on the page. See section 9. |
| Workers logs | `POST /accounts/{account_id}/workers/observability/telemetry/query` | Generally available. Time range at most 7 days, at most 2,000 events per request, logs kept 7 days. |
| Accounts | `GET /accounts` | Needed only if the connector serves more than one account. |

- **Not verified:** whether the REST zone analytics endpoint (`/zones/{id}/analytics/dashboard`) is still served (do not use it; GraphQL only); the endpoint and permission for a zone's Workers routes; per-plan time-range limits of the GraphQL datasets other than the adaptive ones.

**Read-only methods.** Two lot 1 endpoints are `POST` (GraphQL and the telemetry query) although they only read. The core's upstream client must allow `POST` to paths the manifest declares as read queries, and refuse it everywhere else. GraphQL bodies are built by the connector from fixed query templates: Claude never sends raw GraphQL, and `mutation` is impossible by construction. If the core cannot express this today, the change is its own Story with its own committee review (CLAUDE.md, "Adding a connector").

## 6. Tools, lot 1

All read-only, annotated as such, named `cloudflare_<verb>_<object>`. Results are compact, with stable field names and an explicit `truncated` flag.

| Tool | Inputs | Output |
|---|---|---|
| `cloudflare_get_status` | none | Token active or not, token kind, permissions found usable, rate-limit headroom. Never the token or the account id. |
| `cloudflare_list_zones` | `name_contains?`, `status?`, `page?` | Zone id, name, status, type, paused, name servers, activated date. |
| `cloudflare_get_zone` | `zone_id` or `zone_name` | Zone details as above, plus development mode and creation/modification dates. |
| `cloudflare_list_dns_records` | `zone`, `type?`, `name_contains?`, `content_contains?`, `proxied?`, `limit?` (default 50, max 200), `cursor?` | Record id, type, name, content, ttl, proxied, comment, tags, modified date. |
| `cloudflare_list_certificates` | `zone`, `include_inactive?` | Per pack: type, status, authority, hosts, validity days; per certificate: status and expiry date; a flag for any certificate expiring within 30 days. |
| `cloudflare_get_zone_traffic` | `zone`, `since`, `until` (max 31 days back), `group_by?` (`day`, `hour`, `status`, `country`, `path` — fixed list) | Totals and top groups from `httpRequestsAdaptiveGroups`: requests, cached share, status classes. |
| `cloudflare_list_workers` | none | Script id, modified date, compatibility date, handlers, whether observability is on. Depends on the decision in section 9. |
| `cloudflare_query_worker_logs` | `script`, `since`, `until` (max 7 days), `level?`, `limit?` (max 200) | Recent log events, each truncated to a fixed length. Candidate only, see section 9. |

Common behaviour:

- Strict input validation, unknown fields rejected. `zone` accepts an id or an exact name; the name is resolved once per call through `/zones?name=`.
- Errors mapped to clear tool errors: not found, forbidden (with the missing permission when Cloudflare names it), rate limited (with the wait), upstream unavailable, unexpected shape. Never a header, never the token.
- Cloudflare `errors[]` messages are passed on only after a length cap; they can contain names of the owner's resources, so they go to the tool result, never to logs.

## 7. Privacy and logging

Zone names, DNS contents, IP addresses, account ids and log lines are the owner's private data (ADR-0009, ADR-0008):

- never in a log field, a metric label or a span attribute: log the tool name, duration, outcome, counts and the Cloudflare error **code** only;
- never in tests or fixtures: use `example.com`, documentation IP ranges (RFC 5737, RFC 3849) and invented ids;
- the Grafana dashboard gets the connector's events (`upstream_credential_checked`, `upstream_rate_limited` with remaining budget) without any resource name.

## 8. Testing

- Unit tests per tool against the core's fake upstream with recorded Cloudflare shapes (anonymised): paging and cursor, empty results, `success: false`, 403 with a permission error, 404, 429 with `retry-after`, `Ratelimit` headers near zero, timeouts, unexpected envelope.
- Start-up tests: wrong `CLOUDFLARE_TOKEN_KIND`, inactive token, missing account id for an account token, verify endpoint unreachable. Each must refuse to start.
- GraphQL tests: the query sent is always one of the fixed templates; any input that would change the query structure is rejected.
- The core's contract tests (no host outside the manifest, no `DELETE`, `POST` only to declared read paths, bounded results, no credential in logs).
- No test calls the real API.

## 9. Open decisions (owner)

1. **Token kind:** account-owned (recommended, survives the user, scoped to "Specified Domains") or user token.
2. **Zones in scope:** all zones of the account, or a named subset fixed in the token.
3. **Workers listing:** the documented list endpoint is deprecated without a named replacement. Keep `cloudflare_list_workers` on it (and accept that it may break), find the replacement during M0, or drop the tool.
4. **Worker logs tool:** log lines can contain application data. Keep `cloudflare_query_worker_logs` in lot 1, move it to a later Epic, or drop it.
5. **Internal rate budget:** the proposed 300 REST / 60 GraphQL per five minutes, or other values.
6. **Token expiry:** 90 days or 1 year, and where the rotation reminder lives (runbook).
7. **Multiple accounts:** one account per deployment (simpler, recommended) or several.

## 10. Milestones

- **M0 — Verify and plan.** Create the first Story (the Epic exists); re-check every **verified** fact and resolve the **not verified** ones; decide section 9; plan dossier and committee review. Check whether the core accepts read-only `POST` paths.
- **M1 — Client and status.** Cloudflare client on `core/http` (envelope check, paging, rate budget, error mapping), start-up token check, `cloudflare_get_status`, tests.
- **M2 — Lot 1 tools.** Zones, DNS, certificates, traffic; then Workers according to decisions 3 and 4.
- **M3 — Deployment.** Token created by the owner with the restrictions of section 3, secret in the namespace, egress limited to `api.cloudflare.com`, runbook steps and smoke test.
- **M4 — Connect Claude.** Add the custom connector, call each tool once, check `tool_completed` events in Grafana.

## References

All on developers.cloudflare.com, read on 19 December 2026 (page modification date in brackets).

- API overview: https://developers.cloudflare.com/fundamentals/api/ (2026-04-20)
- Make API calls (base URL, bearer header, paging): https://developers.cloudflare.com/fundamentals/api/how-to/make-api-calls/ (2026-04-20)
- Create a token and verify it: https://developers.cloudflare.com/fundamentals/api/get-started/create-token/ (2026-12-18)
- Account-owned tokens: https://developers.cloudflare.com/fundamentals/api/get-started/account-owned-tokens/ (2026-12-18)
- Restrict tokens (IP filtering, expiry): https://developers.cloudflare.com/fundamentals/api/how-to/restrict-tokens/ (2026-04-20)
- Permissions: https://developers.cloudflare.com/fundamentals/api/reference/permissions/ (2026-12-18)
- Limits: https://developers.cloudflare.com/fundamentals/api/reference/limits/ (2026-08-25)
- List zones: https://developers.cloudflare.com/api/resources/zones/methods/list/
- Zone details: https://developers.cloudflare.com/api/resources/zones/methods/get/
- List DNS records: https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/
- Certificate packs: https://developers.cloudflare.com/api/resources/ssl/subresources/certificate_packs/methods/list/
- List accounts: https://developers.cloudflare.com/api/resources/accounts/methods/list/
- Workers scripts (deprecated): https://developers.cloudflare.com/api/resources/workers/subresources/scripts/methods/list/
- GraphQL Analytics API: https://developers.cloudflare.com/analytics/graphql-api/ and limits https://developers.cloudflare.com/analytics/graphql-api/limits/
- Workers telemetry query: https://developers.cloudflare.com/api/observability/telemetry/methods/query/ ; query builder limits https://developers.cloudflare.com/workers/observability/query-builder/ ; Workers logs retention https://developers.cloudflare.com/workers/observability/logs/workers-logs/
- Cloudflare's own MCP servers (alternative not taken): https://developers.cloudflare.com/agents/model-context-protocol/mcp-servers-for-cloudflare
