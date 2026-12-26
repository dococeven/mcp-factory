# Core part 1: configuration, observability gate, authentication, MCP endpoint, dummy connector, contract tests

**story_id**: `CVN-N016-EA-S03` · **epic_id**: `CVN-N016-EA` · **wp**: `wp#279` · **Issue**: #5 · **State**: In specification (reopened on 2026-12-24, ADR-0000) · **Size**: `L`

## 1. User story

> As the **owner**, I want **a shared core that starts one connector only when it is configured, authenticated and observed** so that **every connector inherits these guarantees instead of rewriting them**.

## 2. Context

Third Story of the Epic (`documentation/epics/zotero-epic-seed.md`, Story 3). A first version in TypeScript (PR #26) was closed without merging. Plan: `documentation/reviews/2026-12-24-CVN-N016-EA-S03-core-python-plan.md`.

## 3. Acceptance criteria

- [ ] The six success criteria of the plan, section 9
- [ ] Findings B1, M1, M2 and M3 of the PR review `b18c1b70` covered by tests
- [ ] Obligation carried from S01: coverage threshold raised with the first `core/` code
- [ ] Documentation updated as listed in the plan, section 4.9
- [ ] No ADR violated

## 4. Test plan

See the plan, section 7.

## 5. Dependencies

S01 and S02, both closed.

## 6. PRs

PR #26, closed without merging.

## 7. Closure
