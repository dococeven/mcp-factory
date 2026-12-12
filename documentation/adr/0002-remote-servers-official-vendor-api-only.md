# ADR-0002 — Connectors are remote MCP servers over the vendor's official API only

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The goal is to use the owner's applications from Claude on the web, desktop and mobile. Local MCP servers configured in a desktop app are not available in web or cloud sessions. In December 2026 a widely used community MCP package for one of these applications was compromised through its release pipeline, which shows the risk of delegating account access to third-party code.

## Decision

Every connector produced by the factory is a remote MCP server (HTTP) that talks only to the vendor's official, documented API, using plain `fetch` through the shared HTTP client. A connector does not depend on a third-party client library for that vendor or on a third-party MCP package, and does not drive a desktop application's local API.

## Invariants

- **Invariant 1**: All upstream access of a connector goes through `connectors/<name>/src/client/` and targets only the hosts declared in the connector manifest.
- **Invariant 2**: No dependency whose purpose is to wrap the vendor's API or to provide MCP tools for it.
- **Invariant 3**: Vendor credentials are sent as headers, never in a URL.
- **Invariant 4**: Every upstream fact a connector relies on is cited from the vendor's documentation in the connector design doc, with the date checked.

## Alternatives rejected

- **Install community MCP servers**: third-party code with access to the credentials; single-maintainer supply-chain risk.
- **Local stdio servers**: not reachable from web or mobile sessions.

## Consequences

- **Positive**: Small, auditable connectors; they work from every Claude surface.
- **Negative**: Features are limited to what the official API exposes.
- **Neutral**: The owner maintains the connectors.

## Rollback

Replace a connector with a vetted official one when the vendor publishes it; remove the custom connector in Claude.

## References

- Design: `documentation/design/factory.md`
- Index: `documentation/adr/index.md`
