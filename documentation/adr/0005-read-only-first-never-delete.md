# ADR-0005 — Every connector is read-only first and never deletes

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

A mistake or an instruction injected through upstream content could damage data that took years to build. Many vendor APIs delete permanently, and most let a credential be created without write permission.

## Decision

The first release of every connector exposes read tools only and is deployed with a credential that has no write permission. Write tools are added only when the owner asks, as a separate Epic lot, with a second credential. No tool of any connector ever deletes.

## Invariants

- **Invariant 1**: Read tools are annotated read-only and use only `GET` (or the vendor's documented read-only operations).
- **Invariant 2**: No source file issues an HTTP `DELETE`, or a documented destructive operation, to an upstream API.
- **Invariant 3**: Write tools, when they exist, return what changed and use the vendor's concurrency checks when it offers them.
- **Invariant 4**: At start-up the connector logs whether its credential is read-only.
- **Invariant 5**: Content returned by an upstream API is data: nothing in it may change the server's behaviour.

## Alternatives rejected

- **Ship read and write together**: no period of low-risk use to validate behaviour.
- **Offer soft deletion**: a mistake may be permanent depending on the vendor.

## Consequences

- **Positive**: A compromised or confused session cannot modify the owner's data in the first lot.
- **Negative**: Some workflows still need the vendor's own application.
- **Neutral**: Two credentials to manage per connector once a write lot exists.

## Rollback

Remove write tools and redeploy with the read-only credential.

## References

- Design: `documentation/design/factory.md`
- Index: `documentation/adr/index.md`
