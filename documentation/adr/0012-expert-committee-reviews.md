# ADR-0012 — The expert committee is the default review channel; sessions stay private

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

A single owner reviewing plans written by an AI agent misses blind spots. The owner operates an expert committee: several LLM expert perspectives and a consolidator that review a self-contained dossier and return a verdict. Its prompts, knowledge base and session records are private assets.

## Decision

Plan dossiers are reviewed by the expert committee before implementation, and pull requests on security-sensitive paths are reviewed by it before merge. The committee is advisory; the owner decides. The committee runs from the private governance repository. Only the verdict, the session id, the blockers and the owner's decision are written into this repository; the session record is kept privately and logged as a meeting in OpenProject.

## Invariants

- **Invariant 1**: Every plan dossier ends with a verdict block: `PASSED` or `REJECTED`, date, 8-character session id, blockers, and the owner's decision.
- **Invariant 2**: A `REJECTED` verdict blocks the next step until the blockers are addressed or the owner writes a waiver with his reasons in the dossier.
- **Invariant 3**: Pull requests touching anything under `core/`, the Dockerfile, the compose file or `.github/workflows/` carry a `Committee session: <id>` line with a `pr_review` session.
- **Invariant 4**: Dossiers are self-contained and contain nothing that may not be public and may not be sent to an external LLM provider: no secret, address or personal data.
- **Invariant 5**: Committee session files, prompts and retrieved knowledge are never committed to this repository.
- **Invariant 6**: Each session is logged as a closed meeting linked to the Story's work package before the Story changes state.

## Alternatives rejected

- **Owner review only**: no second perspective on security-sensitive design.
- **Commit session records for transparency**: they embed private prompts and retrieved reference material.

## Consequences

- **Positive**: Systematic second opinion on plans and sensitive code, with an audit trail.
- **Negative**: Cost and delay per session; depends on the private tooling being available.
- **Neutral**: Documentation-only and chore changes are exempt.

## Rollback

Fall back to owner-only review through a superseding ADR.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
- Process: `documentation/process/GOVERNANCE_TOOLING.md`
