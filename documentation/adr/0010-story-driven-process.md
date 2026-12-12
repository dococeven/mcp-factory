# ADR-0010 — Story-driven development process with gated reviews

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The code is written mostly by an AI coding agent. Without a fixed process, work starts without a plan, plans are not reviewed, and merged changes are not traceable to a need.

## Decision

All work is organised as Stories that move through the eight states of `documentation/process/STORY_WORKFLOW.md`. A written plan dossier is reviewed before implementation. Every change reaches `main` through a pull request with automatic code review, squash-merged by the owner. Where Stories live is decided by ADR-0011; who reviews is decided by ADR-0012.

## Invariants

- **Invariant 1**: No commit on `main` other than squash merges of pull requests.
- **Invariant 2**: Every PR title is a conventional commit and its body references a Story id, unless labelled `docs`, `chore` or `trivial`.
- **Invariant 3**: A PR that changes `core/`, `connectors/`, the Dockerfile, the compose file or `.github/workflows/` includes or references a plan dossier under `documentation/reviews/` with a recorded `PASSED` verdict.
- **Invariant 4**: One Story `In progress` at a time.
- **Invariant 5**: The agent never merges and never pushes to `main`.

## Alternatives rejected

- **Direct commits for small changes**: erodes the habit and hides changes from review.
- **A lighter process for a small project**: the owner runs the same process on all his projects; one process is cheaper than two.

## Consequences

- **Positive**: Every change is traceable from need to deployment.
- **Negative**: Overhead for trivial changes, mitigated by the label exemptions.
- **Neutral**: Same process as the owner's other projects.

## Rollback

Lighten specific gates through a superseding ADR; the PR-only rule should stay.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
