# ADR-0003 — Self-hosted containers behind an outbound tunnel

**Status**: `superseded` by ADR-0015 (2026-12-13). Kept as the description of the fallback target.
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

Claude connects to custom connectors from Anthropic's servers, over HTTPS on the standard port, so each server must be publicly reachable. The owner wants vendor credentials to stay on a machine he controls and does not want to open inbound ports on the home network.

## Decision

Each connector runs as a hardened container on the owner's NAS. It publishes no port. A tunnel container opens an outbound tunnel that provides the public HTTPS address on port 443 and forwards to the connector on a private container network. Connector code stays independent of the HTTP entry point so a connector can move to another host.

## Invariants

- **Invariant 1**: A connector container publishes no host port and mounts no NAS share.
- **Invariant 2**: Containers run as non-root, with a read-only root filesystem and all capabilities dropped.
- **Invariant 3**: Only the tunnel container talks to the tunnel provider; no inbound port is opened on the router.
- **Invariant 4**: `connectors/*/src/tools/` and `connectors/*/src/client/` do not import the HTTP framework.

## Alternatives rejected

- **Port forwarding on the home router with dynamic DNS**: exposes the home network and requires certificate management.
- **Serverless hosting**: simpler to operate, but credentials and traffic would sit with a third party; kept as a fallback target, not the default.

## Consequences

- **Positive**: No inbound exposure of the home network; credentials stay at home.
- **Negative**: Availability depends on the NAS and the home connection; tunnel and images must be kept up to date.
- **Neutral**: The public address is reachable by anyone, so ADR-0004 is the only gate.

## Rollback

Stop the tunnel container to remove exposure immediately; redeploy the same code on another host.

## References

- Design: `documentation/design/factory.md`
- Index: `documentation/adr/index.md`
