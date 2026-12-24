# ADR-0006 — Minimal pinned dependencies and no release automation

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The December 2026 compromise of a community Zotero MCP package came through a release workflow that published a malicious version with a valid provenance attestation. This project runs on a home network next to personal data.

## Decision

Dependencies are kept to the minimum, pinned to exact versions with a committed lockfile, and installed with `uv sync --locked`, from wheels only. The repository has no workflow that publishes packages or images. CI only lints, type-checks, tests and scans. Third-party GitHub Actions are pinned by full commit SHA. Container base images are pinned by version.

## Invariants

- **Invariant 1**: `pyproject.toml` declares every dependency with one exact version (`==`), checked by `scripts/check_pins.py`.
- **Invariant 2**: The lockfile is committed and CI fails if it is out of sync.
- **Invariant 3**: No workflow has `packages: write`, `id-token: write` or a publish/push-image step.
- **Invariant 4**: Every `uses:` of a third-party action references a 40-character commit SHA.
- **Invariant 5**: Expected runtime dependencies are limited to the official MCP SDK, the official OpenTelemetry packages (ADR-0013), and what authentication strictly needs; anything else requires an ADR.
- **Invariant 6**: A PR that adds or upgrades a dependency explains why in a `## Dependencies` section of its body.

## Alternatives rejected

- **Version ranges with automatic updates**: silent drift and exposure to compromised releases.
- **Publishing an image to a registry**: creates a release pipeline to protect; the image is built on the deployment machine instead. Amended by ADR-0015 for the cluster target: the owner pushes the image to a private registry, outside this repository; the invariants below are unchanged.

## Consequences

- **Positive**: Small attack surface and reproducible builds.
- **Negative**: Updates are manual and must be scheduled.
- **Neutral**: Some convenience libraries are not used.

## Rollback

Relax a specific invariant through a superseding ADR that states the compensating control.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
