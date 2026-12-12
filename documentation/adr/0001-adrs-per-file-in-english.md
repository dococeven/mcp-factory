# ADR-0001 — ADRs are per-file, numbered, and written in English

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

Decisions on this project are taken in conversation and would otherwise live only in chat history. Reviews, human or automated, need a stable, citable statement of each decision and of the rules it imposes. Review tools and most contributors read English, and the code and documentation are in English.

## Decision

Every decision that constrains future code is recorded as one Markdown file in `documentation/adr/`, named `<NNNN>-<kebab-slug>.md`, built from `documentation/templates/TEMPLATE_adr.md`, listed in `documentation/adr/index.md`, and written in English.

## Invariants

- **Invariant 1**: Each ADR has an `Invariants` section whose items can be checked by reading code or configuration.
- **Invariant 2**: Numbers are never reused or renumbered; a changed decision is a new ADR that supersedes the old one.
- **Invariant 3**: A PR that introduces or changes an ADR updates the index in the same PR.
- **Invariant 4**: ADRs are written in English.

## Alternatives rejected

- **One monolithic ADR file**: grows without bound and makes citations and diffs noisy.
- **Decisions kept in issues and PR threads**: not versioned with the code and not readable offline or by review tooling.

## Consequences

- **Positive**: Decisions are citable by number in code review instructions and tests.
- **Negative**: A small writing cost for each structural decision.
- **Neutral**: Existing notes in other languages stay outside the ADR folder.

## Rollback

Stop adding ADRs; existing files remain as historical record.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
