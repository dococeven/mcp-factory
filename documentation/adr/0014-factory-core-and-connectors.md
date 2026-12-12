# ADR-0014 — A factory: one shared core, one package and one container per connector

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The project is not one server but a way of producing MCP servers for the owner's applications. Zotero is the first. Authentication, observability, configuration, the HTTP entry point, upstream request discipline, tests and deployment are the same for every connector and are where the security and operations risk lies; writing them once per connector would multiply that risk.

## Decision

The repository is a factory. `core/` holds everything that is not specific to a vendor. Each connector is a package under `connectors/<name>/` that declares a manifest (name, tools, required configuration, upstream hosts) and contains only its vendor client and its tools. Each connector is delivered by an Epic. Each connector runs as its own process and container, with its own credential, its own public path and its own service name in the observability chain.

## Invariants

- **Invariant 1**: `core/` never imports from `connectors/`; a connector never imports from another connector.
- **Invariant 2**: A connector contains no authentication, observability, configuration-loading or HTTP-server code: it uses `core/`.
- **Invariant 3**: A connector process loads exactly one connector and receives only that connector's credentials.
- **Invariant 4**: Tool names are prefixed with the connector name (`<connector>_<verb>_<object>`); the observability service name is `mcp-<connector>`.
- **Invariant 5**: A new connector is added by creating its package from `templates/connector/`, its design doc under `documentation/connectors/<name>/`, and one entry in the connector registry; no change to `core/` is needed for a connector that fits the pattern.
- **Invariant 6**: A change to `core/` runs the contract tests of every connector.
- **Invariant 7**: ADR-0002 to ADR-0013 apply to every connector without exception; a connector cannot waive them in its own design doc.

## Alternatives rejected

- **One repository per connector**: the shared core would be copied or published as a package, which ADR-0006 forbids automating.
- **One process serving all connectors**: one compromise or one bug would expose every credential; a broken connector would stop the others.

## Consequences

- **Positive**: The second connector costs a client and a set of tools, not a new security and operations review.
- **Negative**: More structure than a single server needs on day one; the core's shape is fixed with only one connector as evidence and may need a revision at the second.
- **Neutral**: One Epic per connector, plus Epics for the core.

## Rollback

Collapse to a single-connector layout through a superseding ADR if no second connector is built.

## References

- Design: `documentation/design/factory.md`
- Index: `documentation/adr/index.md`
- Connector design docs: `documentation/connectors/`
