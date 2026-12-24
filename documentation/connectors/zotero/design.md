# Zotero connector — design

First connector of mcp-factory. Authentication, configuration, observability, the MCP endpoint and upstream request discipline come from `core/` (see `documentation/design/factory.md`); this document covers what is specific to Zotero. Where a section below describes those shared parts, read it as a requirement on the core.

Status: draft for milestone 0. Facts marked **verified** were checked against official documentation on 12 December 2026. Everything else must be checked by whoever implements it.

## 1. Goal and scope

Expose a personal Zotero library to Claude as a remote MCP server.

- **Lot 1 (this specification):** read-only tools.
- **Lot 2 (later, on request):** add a reference, correct fields, add a note, manage tags and collections, attach a link.
- **Possible later addition:** send the PDF of tagged items to a cloud folder read by an e-reader.

Out of scope, permanently: deleting items, uploading files, group libraries, bulk edits across the whole library.

## 2. Architecture

```
Claude (Anthropic servers)
   │  HTTPS, port 443
   ▼
Cluster ingress (TLS, managed certificate)
   │  HTTP, inside an isolated namespace
   ▼
mcp-zotero pod  ──HTTPS──▶  api.zotero.org
```

- The connection to the server comes from Anthropic's servers, not from the user's device. The server must therefore be reachable from the public internet over HTTPS on the standard port. Claude does not accept a URL with a custom port. **Verified.**
- Local MCP servers configured in the desktop app are not available in the web app or in cloud sessions, which is why this server is remote. **Verified.**
- Deployment target and isolation rules: ADR-0015. The earlier NAS-and-tunnel design is kept as a fallback only.

## 3. Authentication of the MCP server

Claude offers these options when a custom connector is added (**verified**, Claude connector documentation):

- **OAuth** ("Sign in now" or "Sign in when needed"). Claude identifies itself with a Client ID Metadata Document hosted by Anthropic (recommended), with Dynamic Client Registration, or with a client ID the owner pre-registered at the authorization server.
- **No sign-in + request headers.** A fixed credential (for example `Authorization: Bearer <token>`) that Claude stores and sends on every request. This feature is in beta and limited to some organizations; if the "Request headers" section does not appear in the dialog, it is not available.
- Authentication settings cannot be edited after the connector is added; it must be removed and re-added.

The server implements authentication as a small pluggable layer with two modes, selected by configuration:

| Mode | When | Behaviour |
|---|---|---|
| `token` | The owner's account shows "Request headers" | Compare the bearer token to a long random secret, in constant time. 401 with a `WWW-Authenticate: Bearer` challenge otherwise. |
| `oauth` | Otherwise | Act as an OAuth **resource server**: validate access tokens issued by an external authorization server (issuer, audience, signature via JWKS, expiry), and publish RFC 9728 protected resource metadata. |

Notes for `oauth` mode:

- The current MCP TypeScript SDK treats its built-in authorization-server helpers as legacy and recommends a dedicated identity provider. **Verified for the TypeScript SDK; to be checked again for the Python SDK in `CVN-N016-EA-S03`.** Do not build an authorization server in this project.
- The "use your own OAuth client" option means the identity provider does not need to support dynamic registration: a pre-registered public client with PKCE is enough. Read Claude's "Authentication for connectors" page for the exact redirect URI and requirements before choosing a provider.
- Which identity provider to use is an open decision (section 9).

Implement `token` mode first. It is also what local development and tests use.

## 4. Configuration

All configuration through environment variables (or files for secrets). Names are indicative.

| Variable | Purpose |
|---|---|
| `ZOTERO_API_KEY` or `ZOTERO_API_KEY_FILE` | Zotero Web API key. Start with a key that has library read access only. |
| `ZOTERO_USER_ID` | Numeric Zotero user ID. Can be discovered from the key at start-up instead. |
| `AUTH_MODE` | `token` or `oauth`. No default: the server refuses to start without it. |
| `AUTH_TOKEN` or `AUTH_TOKEN_FILE` | Shared secret for `token` mode. Reject values shorter than 32 characters. |
| `OAUTH_ISSUER`, `OAUTH_AUDIENCE`, `OAUTH_JWKS_URL` | For `oauth` mode. |
| `PUBLIC_BASE_URL` | Public HTTPS URL of the server, used in metadata. Never committed. |
- Observability (ADR-0013), all required: `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS` (or `_FILE` variant for the credential), `OTEL_SERVICE_NAME`; `OBS_STARTUP_TIMEOUT_S`, `OBS_FAIL_CLOSED_AFTER_S`. The process exits at start-up if the first export is not accepted.
| `PORT` | Internal listening port. |
| `LOG_LEVEL` | `info` by default. |

At start-up the server checks the Zotero key's permissions (the API exposes the current key's access rights: library, files, notes, write — **verified** that these four rights exist) and logs, without the key, whether it is read-only.

## 5. Zotero Web API facts

Sources: Zotero Web API v3 documentation, pages "Basics", "Write Requests", "Full-Text Content", "File Uploads". Re-read them before implementing.

- Base URL `https://api.zotero.org`, user library under `/users/<userID>/`. Send the API version header and the key as a header, never in the URL.
- **Search (verified):** `q` searches titles and creator fields by default; `qmode=everything` also searches full-text content. `itemType` and `tag` accept boolean syntax (OR with `||`, NOT with a leading `-`). `itemKey` takes up to 50 keys.
- **Paging (verified):** `limit` 1 to 100, default 25. Formatted bibliography (`format=bib`) is capped at 150 items.
- **Formats (verified):** `include=bib` or `include=citation` with `style` and `locale`; export formats include `bibtex`, `biblatex`, `csljson`, `ris`.
- **Endpoints (verified):** `/collections`, `/collections/top`, `/collections/<key>/collections`, `/collections/<key>/items`, `/items`, `/items/top`, `/items/<key>`, `/items/<key>/children`, `/tags`.
- **Full text (verified):** `/items/<attachmentKey>/fulltext` returns the indexed text of an attachment with page or character counts. It does **not** give the page of a passage. Full text is only present if it was indexed in the desktop app and full-text sync is on.
- **Rate limits (verified):** no more than 4 concurrent requests per key; honour `Backoff` and `Retry-After`.
- **Files (verified):** attachment files are downloadable through the API only when they are stored in Zotero Storage, not with WebDAV sync or linked files.
- **Writes (for lot 2, verified):** create from an item template; update with `PATCH` and the item version; a version conflict returns 412; at most 50 objects per write request; notes and attachments are children via `parentItem`; tags and collections are properties of the item.
- **Not verified:** whether annotation items (highlights) are returned as children of attachments; the exact shape of a linked-URL attachment; whether `DELETE` goes through the trash (a forum post says it does not).
- **Add by DOI:** not provided by the Web API. Zotero's suggested route is their translation server; Crossref is an alternative. Lot 2 decision.

## 6. Tools, lot 1

All tools are read-only and must be annotated as such. Names are indicative; keep them short and consistent. Every result is compact JSON-like text with stable field names; long lists are truncated with an explicit `truncated` flag and a way to get the next page.

| Tool | Inputs | Output |
|---|---|---|
| `zotero_status` | none | Library reachable or not, key permissions (read-only or not), server version. Never the key. |
| `zotero_search_items` | `query?`, `fulltext?` (bool), `tags?`, `item_types?`, `collection_key?`, `limit?` (default 20, max 50), `start?` | Items: key, type, title, creators (short), year, publication, DOI, tags, number of children. Excludes attachments and notes unless asked. |
| `zotero_get_item` | `item_key` | Full metadata, abstract, collections, tags, and children summarised: notes (key, first line), attachments (key, title, content type, whether full text exists). |
| `zotero_list_collections` | `parent_key?` | Collection tree one level at a time: key, name, number of items, has children. |
| `zotero_list_tags` | `prefix?`, `limit?` | Tags with item counts where the API provides them. |
| `zotero_get_notes` | `item_key` | Child notes as plain text (HTML stripped), and annotations if the API returns them. |
| `zotero_get_fulltext` | `attachment_key`, `offset?`, `max_chars?` (default 8,000, max 20,000) | A slice of the indexed text, total length, and whether more remains. The slicing is done by this server. |
| `zotero_format_references` | `item_keys` (max 50) or `collection_key`, `format` (`bibliography`, `citation`, `bibtex`, `csljson`), `style?` (default `apa`), `locale?` | Formatted references or export text. |

Behaviour common to all tools:

- Validate inputs strictly; reject unknown fields.
- Map Zotero errors to clear tool errors (not found, forbidden, rate limited with the delay, upstream unavailable). Never include request headers in an error.
- Respect the concurrency limit with a small internal queue.
- Time out upstream calls and say so.

## 7. Non-functional requirements

- **Security:** see `SECURITY.md`. In short: mandatory auth, secrets from the environment, strict input validation, body size limit, basic rate limiting per client, no stack traces in responses.
- **Observability:** structured logs to stdout: timestamp, tool name, duration, outcome. No query text and no library content at `info` level.
- **Footprint:** one process, tens of megabytes of memory, no database, no disk writes.
- **Portability:** the tool and Zotero layers must not depend on the HTTP framework, so the same code can later be served from another host (for example a serverless platform) with a different entry point.

## 8. Testing

- Unit tests for every tool against a mocked Zotero API, including: paging, empty results, 403, 404, 412 (lot 2), 429 with `Retry-After`, `Backoff` header, timeouts.
- Auth tests: missing token, wrong token, short configured token rejected at start-up, server refuses to start without `AUTH_MODE`.
- A script that runs the server locally with a fake Zotero API so the MCP endpoint can be exercised with the official MCP inspector.
- No test touches the network.

## 9. Open decisions (owner)

1. **Auth mode:** `token` if the owner's Claude account shows "Request headers"; otherwise `oauth`, and then which identity provider.
2. **Tunnel (fallback target only, see ADR-0015):** Tailscale Funnel (no domain needed; beta; public `ts.net` address) or Cloudflare Tunnel (needs a domain whose DNS is on Cloudflare).
3. **License** of this public repository.
4. **Add by DOI** route for lot 2.
5. Whether to keep a second deployment target (serverless) alive.

## 10. Milestones

- **M0 — Verify and plan.** Read the current MCP SDK docs, Claude's "Build an MCP server" and "Authentication for connectors" pages, and the Zotero pages. Record versions and any correction to this specification. Propose the file layout.
- **M1 — Skeleton.** Project setup, `zotero_status` only, `token` auth, tests, CI (lint, type-check, test).
- **M2 — Lot 1 tools.** Zotero client with queue and back-off, the seven remaining tools, tests.
- **M3 — Container.** Dockerfile, generic Helm chart, hardening, local run with a dummy key.
- **M4 — Cluster deployment.** Follow and correct `documentation/runbooks/deploy-cluster.md` on the real cluster; first with a dummy tool only, then with a read-only Zotero key.
- **M5 — Connect Claude.** Add the custom connector, run through each tool, record what works.
- **Later — Lot 2**, then the e-reader delivery.

## References

- Zotero Web API v3: https://www.zotero.org/support/dev/web_api/v3/basics
- Zotero write requests: https://www.zotero.org/support/dev/web_api/v3/write_requests
- Zotero full-text content: https://www.zotero.org/support/dev/web_api/v3/fulltext_content
- Claude, add a custom connector: https://claude.com/docs/connectors/custom/add-unlisted
- Claude, build an MCP server: https://claude.com/docs/connectors/building/index.md
- Claude, authentication for connectors: https://claude.com/docs/connectors/building/authentication.md
- MCP Python SDK: https://py.sdk.modelcontextprotocol.io/
- MCP TypeScript SDK, authorization (source of the statement above on authorization servers, to be checked again for Python): https://ts.sdk.modelcontextprotocol.io/v2/serving/authorization
- Tailscale Funnel: https://tailscale.com/docs/features/tailscale-funnel
- Tailscale Docker parameters: https://tailscale.com/docs/features/containers/docker/docker-params
