# mcp-factory — design

## Purpose

Produce remote MCP servers for the owner's applications, each small enough to audit, all sharing the parts where the risk lies: authentication, observability, configuration, the HTTP entry point, upstream request discipline, tests and deployment. Structure: ADR-0014.

## What the core provides to every connector

| Area | Provided by `core/` | ADR |
|---|---|---|
| Authentication of Claude's requests | `token` mode, mandatory; `oauth` (resource server) when a Story needs it | 0004 |
| Configuration | typed loading from environment or secret files, fail-fast | 0007 |
| Observability | OpenTelemetry events, start-up and runtime gates, redaction | 0008, 0013 |
| Upstream calls | allowed hosts from the manifest, queue, back-off, error mapping, no `DELETE` | 0002, 0005 |
| MCP endpoint | Streamable HTTP at `/mcp`, tool registration from the manifest | 0014 |
| Tests | fake upstream server; contract tests every connector must pass | 0014 |
| Delivery | one Dockerfile parameterised by connector, generic Helm chart, isolated namespace, runbook | 0015, 0006 |

## What a connector provides

A manifest (name, tools, required configuration keys, upstream hosts, read-only declaration), a vendor client, tools, tests against the fake upstream, a design doc citing the vendor's documentation, and the events it adds to the dashboard.

The `dummy` connector has no vendor. It is the permanent reference that tells a fault of the core from a fault of a connector; it is no longer deployed once Zotero is.

## Contract tests (every connector)

Unauthenticated request refused before any tool code; start-up refused without observability export; start-up refused on missing configuration; no upstream host outside the manifest; no `DELETE`; every tool emits `tool_called` and `tool_completed`; tool results bounded with an explicit truncation flag; no credential in any log field or tool result.

## Roadmap

| Epic | Content |
|---|---|
| 1 — Zotero connector | Factory bootstrap and core (its first Stories), then the Zotero read-only tools. `documentation/connectors/zotero/design.md` |
| later | Next connectors, one Epic each; write lots, one Epic each, on the owner's request |

The core is extracted while building the first connector, not designed in the abstract: only what Zotero needs is built, in the place where the second connector will find it.

## Open decisions (owner)

- Identity provider, only if `oauth` is ever needed: request headers, used by `token` mode, are available on every Claude plan (checked 24 December 2026).
- Image registry, and whether the image is built on the owner's machine or by his private pipeline.
- Public host name scheme: one host per connector or one host with one path per connector.
- Whether the cluster's network plugin enforces NetworkPolicy and supports host-name egress filtering (to verify in the feasibility Story).

## References

- MCP specification and TypeScript SDK; Claude custom connector documentation: links and versions are recorded in the bootstrap Story's plan dossier.
- MCP `2026-07-28`, SDK v2 and OpenTelemetry packages as used by the core: `documentation/reviews/2026-12-24-CVN-N016-EA-S03-core-part-1-plan.md`.
