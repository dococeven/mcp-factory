# Repository bootstrap: workspace, toolchain, CI green on an empty project

**story_id**: `CVN-N016-EA-S01` · **epic_id**: `CVN-N016-EA` · **wp**: `wp#277` · **Issue**: #3 · **State**: Developed (reopened on 2026-12-24, ADR-0000) · **Size**: `M`

## 1. User story

> As the **owner**, I want **a Python workspace with a pinned toolchain behind every Makefile target** so that **the following Stories start from a green CI and reproducible local runs**.

## 2. Context

First Story of the Epic (`documentation/epics/zotero-epic-seed.md`, Story 1). First delivered with a TypeScript toolchain (PR #20), then reopened by the owner: all code is written in Python (ADR-0000).

## 3. Acceptance criteria

- [ ] TypeScript toolchain removed; CI refuses its return (ADR-0000)
- [ ] Python version pinned in `.python-version`; development tools pinned to exact versions, lockfile committed (ADR-0006)
- [ ] No runtime dependency: the MCP SDK and OpenTelemetry are introduced by S03
- [ ] `install`, `format`, `lint`, `typecheck`, the test targets, `qa` and `security` work with the Python tools; `run-local` keeps refusing until S03
- [ ] Isolation between `core/` and the connectors, and between connectors, enforced by lint (ADR-0014)
- [ ] `make qa` and CI green
- [ ] Guardrail G4, documentation and ADR wording adapted

## 4. Test plan

See section 7 of `documentation/reviews/2026-12-24-CVN-N016-EA-S01-python-toolchain-plan.md`.

## 5. Dependencies

Dev dependencies only, each justified in the PR's `## Dependencies` section (ADR-0006 invariant 6).

## 6. PRs

PR #28. Plan: `documentation/reviews/2026-12-24-CVN-N016-EA-S01-python-toolchain-plan.md` (PASSED, session `e78f7c2e`, `meeting#281`).

First delivery, replaced: PR #20, plan of 2026-12-23 (session `66f4efb3`).

## 7. Closure
