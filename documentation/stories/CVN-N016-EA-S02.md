# GitHub settings, CodeRabbit, governance wiring, observability probe passing

**story_id**: `CVN-N016-EA-S02` · **epic_id**: `CVN-N016-EA` · **wp**: `wp#278` · **Issue**: #4 · **State**: Closed · **Size**: `S`

## 1. User story

> As the **owner**, I want **the repository settings, the PR guardrails and the governance wiring to enforce the process on their own** so that **nothing reaches `main` without the checks, the plan and the reviews the ADRs require**.

## 2. Context

Second Story of the Epic (`documentation/epics/zotero-epic-seed.md`, Story 2). Already done before this Story: squash-only merges, secret scanning and push protection, SHA-pinned Actions, read-only `GITHUB_TOKEN`, labels, CodeRabbit (PR #20 was reviewed), the governance wiring cloned from Areopagus (PR #19) and a passing `make obs-check`.

## 3. Acceptance criteria

- [ ] The `main` ruleset requires the status checks `qa`, `repo-hygiene` and `guardrails` (applied by the owner)
- [ ] Private vulnerability reporting enabled (applied by the owner)
- [ ] `GITHUB_SETUP.md` records the settings and a read-only `gh api` verification of each
- [ ] Guardrails G3 and G5 treat `deploy/` as a sensitive path (ADR-0015); G3 accepts only a filled `PASSED` verdict line with a committee session id
- [ ] `GOVERNANCE_TOOLING.md` records the probe's prerequisites (collector port-forward) and the probe service name
- [ ] PRs #13, #14 and #18 closed as superseded
- [ ] No ADR violated

## 4. Test plan

## 5. Dependencies

## 6. PRs

PR #25. Plan: `documentation/reviews/2026-12-23-CVN-N016-EA-S02-github-settings-guardrails-plan.md` (PASSED, session `ea22fbe1`).

## 7. Closure

PR #25 squash-merged as `a370000`. Validation of the criteria: closing comment of issue #4.
