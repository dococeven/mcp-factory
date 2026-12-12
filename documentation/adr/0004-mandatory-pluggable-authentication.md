# ADR-0004 — Authentication is mandatory and pluggable

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The public address can be discovered. Without authentication anyone could read the library. Claude supports OAuth for custom connectors and, for some accounts, a fixed credential sent as a request header; which one is available to the owner is not known at design time.

## Decision

Authentication is a small layer in `core/auth/` with two modes selected by `AUTH_MODE`: `token` (constant-time comparison of a bearer token with a long random secret) and `oauth` (the server is an OAuth resource server that validates access tokens from an external identity provider and publishes protected-resource metadata). There is no unauthenticated mode. The project does not implement an authorization server.

## Invariants

- **Invariant 1**: The process exits at start-up if `AUTH_MODE` is unset or invalid, or if the selected mode is not fully configured.
- **Invariant 2**: A token shorter than 32 characters is rejected at start-up.
- **Invariant 3**: Every request to `/mcp` is authenticated before any tool code runs; failures return 401 with no detail.
- **Invariant 4**: Token comparison is constant-time.
- **Invariant 5**: No code path issues tokens.

## Alternatives rejected

- **No authentication, secret URL only**: URLs leak through logs, history and tunnels.
- **Build an authorization server in this project**: large attack surface; the MCP SDK itself recommends a dedicated identity provider.

## Consequences

- **Positive**: The library is protected even though the address is public.
- **Negative**: `oauth` mode requires choosing and configuring an identity provider.
- **Neutral**: Changing the auth mode requires removing and re-adding the connector in Claude.

## Rollback

None: removing authentication is not an option. Switching mode is a configuration change.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
