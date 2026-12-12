# ADR-0007 — No silent fallback

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

Servers that guess when configuration or upstream data is wrong fail later and far from the cause. A connector that quietly returns partial or default data makes Claude give wrong answers with confidence.

## Decision

Invalid or missing configuration, an unexpected response shape from the Zotero API, a missing permission, or an input that fails validation produces an explicit error. The server never substitutes a default for a required value and never returns an empty result in place of an error.

## Invariants

- **Invariant 1**: Configuration is validated at start-up; any missing required value stops the process with a message naming the variable (never its value).
- **Invariant 2**: Tool inputs are validated against a strict schema; unknown fields are rejected.
- **Invariant 3**: Upstream errors are mapped to explicit tool errors (not found, forbidden, rate-limited with delay, upstream unavailable); they are never converted to empty results.
- **Invariant 4**: Truncated results carry an explicit `truncated` flag and a way to get the next page.
- **Invariant 5**: No `catch` block swallows an error without logging an event and rethrowing or returning an error result.

## Alternatives rejected

- **Best-effort defaults**: hide misconfiguration until it causes wrong output.
- **Returning empty lists on upstream failure**: indistinguishable from a genuine empty result.

## Consequences

- **Positive**: Failures are visible at the point of cause.
- **Negative**: More explicit error handling code.
- **Neutral**: The server may refuse to start where a lenient one would run.

## Rollback

Not applicable; individual defaults can be introduced only for optional values documented in the design doc.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
