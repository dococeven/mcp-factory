# ADR-0018 — Tool inputs are described and validated with Zod

**Status**: `active`
**Date**: 2026-12-24
**Introduced by**: `CVN-N016-EA-S03`

---

## Context

ADR-0007 requires strict validation of tool inputs. ADR-0006, invariant 5, limits runtime dependencies to the MCP SDK, OpenTelemetry and what authentication needs, and asks for an ADR for anything else. The MCP SDK depends on Zod and documents it as its default schema library.

## Decision

Each tool describes its input with one Zod schema. It gives the published JSON Schema, the validation and the TypeScript type. Zod is a direct dependency, pinned to the version that the SDK installs.

## Invariants

- **Invariant 1**: Every input object is built with `z.strictObject`, at every level and also when a tool takes no input. `z.object` drops unknown fields silently. Checked at start-up.
- **Invariant 2**: One copy of Zod in the lockfile: it is upgraded together with the MCP SDK.
- **Invariant 3**: Configuration is not validated with Zod: its messages may quote a value.

## Alternatives rejected

- **Plain JSON Schema**: TypeScript types would be written by hand, and nothing would check them against the schema.
- **Zod imported through the SDK without declaring it**: an undeclared dependency, which an SDK upgrade could change unseen.

## Consequences

- **Positive**: No new package in the tree; types and validation cannot diverge.
- **Negative**: A major version of Zod must be followed when the SDK moves to it.

## Rollback

Replace the schemas in `connectors/*/src/tools/` and the two functions of `core/server/manifest.ts` that use Zod.

## References

- Plan: `documentation/reviews/2026-12-24-CVN-N016-EA-S03-core-part-1-plan.md`, measurements M5 to M7
- Related ADRs: 0006, 0007
