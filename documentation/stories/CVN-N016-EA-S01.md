# Repository bootstrap: workspace, toolchain, CI green on an empty project

**story_id**: `CVN-N016-EA-S01` · **epic_id**: `CVN-N016-EA` · **wp**: `wp#277` · **Issue**: #3 · **State**: Closed · **Size**: `M`

## 1. User story

> As the **owner**, I want **a TypeScript workspace with a pinned toolchain and every Makefile target backed by a real npm script** so that **the following Stories start from a green CI and reproducible local runs**.

## 2. Context

First Story of the Epic (`documentation/epics/zotero-epic-seed.md`, Story 1). The Makefile targets exist; the npm scripts behind them do not. Session 0 of `documentation/process/CLAUDE_CODE_SESSIONS.md` defines the content of the plan dossier.

## 3. Acceptance criteria

- [ ] Node.js LTS version chosen from the official release schedule, pinned in `.nvmrc`, with the date checked
- [ ] No runtime dependency: MCP SDK v2 and OpenTelemetry are introduced by S03, which verifies their exact versions, peer dependencies and documentation links before installing them (committee session `66f4efb3`)
- [ ] Minimal dev toolchain (TypeScript 7 strict, oxlint, Prettier, Vitest) pinned to exact versions, lockfile committed (ADR-0006 invariants 1–2)
- [ ] One npm script behind each Makefile target: `format`, `lint`, `typecheck`, `test:unit`, `test:integration`, `test:cov`, `dev:fake`
- [ ] `.nvmrc` and the devcontainer image tag pinned by version
- [ ] `make qa` and CI green on the empty project
- [ ] Documentation updated: `CLAUDE.md` (commands), `CHANGELOG.md`
- [ ] No ADR violated (scan `documentation/adr/index.md`)

## 4. Test plan

`make install`, `make qa` locally; CI `qa` job green on the PR. One trivial unit test proves the runner and coverage work.

## 5. Dependencies

Dev dependencies only, each justified in the PR's `## Dependencies` section (ADR-0006 invariant 6).

## 6. PRs

PR #20. Plan: `documentation/reviews/2026-12-23-CVN-N016-EA-S01-repository-bootstrap-plan.md` (PASSED, session `66f4efb3`).

## 7. Closure

PR #20 squash-merged as `175f223`. Validation of the criteria: closing comment of issue #3.
