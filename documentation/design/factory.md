# mcp-factory — design

## Purpose

Produce remote MCP servers for the owner's applications, each small enough to audit, all sharing the parts where the risk lies: authentication, observability, configuration, the HTTP entry point, upstream request discipline, tests and deployment. Structure: ADR-0014.

## What the core provides to every connector

| Area | Provided by `core/` | ADR |
|---|---|---|
| Authentication of Claude's requests | `token` and `oauth` (resource server) modes, mandatory | 0004 |
| Configuration | typed loading from environment or secret files, fail-fast | 0007 |
| Observability | OpenTelemetry events, start-up and runtime gates, redaction | 0008, 0013 |
| Upstream calls | allowed hosts from the manifest, queue, back-off, error mapping, no `DELETE` | 0002, 0005 |
| MCP endpoint | Streamable HTTP at `/mcp`, tool registration from the manifest | 0014 |
| Tests | fake upstream server; contract tests every connector must pass | 0014 |
| Delivery | one Dockerfile parameterised by connector, generic Helm chart, isolated namespace, runbook | 0015, 0006 |

## What a connector provides

A manifest (name, tools, required configuration keys, upstream hosts, read-only declaration), a vendor client, tools, tests against the fake upstream, a design doc citing the vendor's documentation, and the events it adds to the dashboard.

## Contract tests (every connector)

Unauthenticated request refused before any tool code; start-up refused without observability export; start-up refused on missing configuration; no upstream host outside the manifest; no `DELETE`; every tool emits `tool_called` and `tool_completed`; tool results bounded with an explicit truncation flag; no credential in any log field or tool result.

## Roadmap

| Epic | Content |
|---|---|
| 1 — Zotero connector | Factory bootstrap and core (its first Stories), then the Zotero read-only tools. `documentation/connectors/zotero/design.md` |
| later | Next connectors, one Epic each; write lots, one Epic each, on the owner's request |

The core is extracted while building the first connector, not designed in the abstract: only what Zotero needs is built, in the place where the second connector will find it.

## Open decisions (owner)

- Authentication mode available on the owner's Claude account (request header or OAuth) and, for OAuth, the identity provider.
- Image registry, and whether the image is built on the owner's machine or by his private pipeline.
- Public host name scheme: one host per connector or one host with one path per connector.
- Whether the cluster's network plugin enforces NetworkPolicy and supports host-name egress filtering (to verify in the feasibility Story).
- Python workspace tooling (decided in the bootstrap Story, with exact versions).

## References

- MCP specification and Python SDK; Claude custom connector documentation: links are in the references of `documentation/connectors/zotero/design.md`; the runtime versions are chosen and recorded by the Story that installs them.
