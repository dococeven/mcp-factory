# Plan — CVN-N016-EA-S02 — GitHub settings, CodeRabbit, governance wiring, observability probe passing

**Story**: `CVN-N016-EA-S02` · **wp**: `wp#278` · **Issue**: #4 · **Date**: 2026-12-24 · **Revision**: 3

**Previous reviews**: revision 1 (digest `b7bed988…7f`), manual session `b3d6904d`, `REJECTED`, no meeting; revision 2 not submitted. B1 → §3.c owner check; B2 → §3.c trigger, §5 checks 10–13; M1 → §3.a; M2 → §5 checks 8–9; M3 → §6.

## 1. Goal and scope

mcp-factory, a public repository of self-hosted MCP connectors, relies (ADR-0010) on the `guardrails` job (G1–G6), CI (`qa`, `repo-hygiene`), CodeRabbit and the owner's private governance tooling behind `make`.

**Delivers**: the remaining repository settings and their verification, the guardrails fix for `deploy/`, the owner's merge check for committee sessions, and the governance documentation matching the wiring in place. **Out of scope**: the chores in PRs #12, #15, #16; any code in `core/` or `connectors/`.

## 2. Current state (read on 2026-12-23 with `gh api`)

Already in place: squash-only merges with head branches deleted; a `main` ruleset requiring a PR, linear history, no force push, no deletion, no bypass; SHA-pinned Actions, read-only `GITHUB_TOKEN`; secret scanning, push protection, Dependabot alerts; the four labels; no secret, no variable; CodeRabbit; the governance wiring and a passing `make obs-check` (PR #19). **Missing**: required status checks and private vulnerability reporting. Changing them is the owner's (skill standard, rule 4); this Story gives the values and checks the result read-only.

## 3. Approach

**a. Settings (owner, GitHub UI)**: `protect-main` ruleset requires `qa`, `repo-hygiene` and `guardrails`, source GitHub Actions, **"require branches to be up to date" on** (several independent PRs open: each is re-tested on the current `main`), no bypass. Enable private vulnerability reporting.

**b. `documentation/process/GITHUB_SETUP.md`**: the required checks and strict mode; a "Verify" section with one read-only `gh api` command per setting and its expected value.

**c. Guardrails (`.github/workflows/pr-workflow-guardrails.yml`)**, from draft PR #13, never reviewed:

- G3 and G5 add `deploy/` to their path lists (ADR-0015 puts the Helm chart and its NetworkPolicy there).
- G3 accepts a dossier only if its verdict line reads `PASSED` and carries an 8-hex committee session id on the same line.
- G5 accepts `Committee session: <8 hex>`, plain or bold, exactly 8 lower-case hex characters.
- **Trigger**: the workflow already runs on `edited`, so adding the session id to the body re-runs G5 without a commit. Proved by §5 checks 10–13.
- **Split of responsibility (B1)**: G5 checks that a well-formed session id is present; it cannot check the session itself, which is private (ADR-0012). The owner checks the rest before merging a sensitive PR. Added to `STORY_WORKFLOW.md` (merge step) and as a checkbox in the PR template: *"Before merging a sensitive PR, the owner verifies that the referenced committee session exists, belongs to the same Story, has an accepted verdict and covers the current changes. Any later implementation change invalidates the review."*
- **Reviewed commit**: the PR body records the reviewed commit after the session id: `Committee session: <8 hex> (reviewed at <sha>)`. A conflict-free merge from `main` does not invalidate the review; any other later commit to a sensitive path does. Both rules go into `STORY_WORKFLOW.md` and the PR template at implementation.

**d. `documentation/process/GOVERNANCE_TOOLING.md`**: `make obs-check` needs the port-forward to the cluster's OTLP collector on port 4318 (otherwise `stage=export`); the probe's service name, set in the owner's `.governance.mk`, must be `mcp-factory-governance`.

**e. Housekeeping**: once checks 1–13 pass, close #13 (absorbed), #14 (superseded by `make story-create`) and #18 (superseded by PR #19), each with a comment naming this Story.

`CHANGELOG.md` and the Story file are updated.

## 4. ADR check

ADR-0006: no dependency, Actions stay pinned. ADR-0009/0011: no address; the verification prints settings only. ADR-0010: required checks make the process enforceable. ADR-0012: this PR changes `.github/workflows/`, so it needs a committee `pr_review`; the session stays private, hence the owner check. ADR-0015 (on `main` since PR #11): `deploy/` becomes sensitive. No new ADR.

## 5. Test plan

G3 and G5 shell fragments run on sample inputs, recorded in the PR:

| # | Input | Expected |
|---|---|---|
| 1 | change under `deploy/`, no dossier | G3 fails |
| 2 | dossier with the template line `PASSED \| REJECTED` | G3 fails |
| 3 | dossier `PASSED` without session id | G3 fails |
| 4 | dossier `PASSED` with `Committee session: \`66f4efb3\`` | G3 passes |
| 5 | change under `deploy/`, body without session | G5 fails |
| 6 | body `**Committee session**: \`1a2b3c4d\`` | G5 passes |
| 7 | body with an upper-case or 7-character id | G5 fails |
| 8 | body with a 9-character hex id | G5 fails |
| 9 | dossier `REJECTED` with a valid session id | G3 fails |

On this PR (sensitive: it changes `.github/workflows/`), by editing the body only, no commit:

| # | Action | Expected |
|---|---|---|
| 10 | PR opened without session id | new `guardrails` run, G5 red |
| 11 | session id added to the body | new run, G5 green |
| 12 | session id removed | new run, G5 red |
| 13 | session id restored | new run, G5 green |

Settings: the "Verify" commands return the expected values; check 10 shows the merge button blocked while `guardrails` is red.

## 6. Risks and rollback

- **Path filters**: the three jobs run on every PR today (#20, #24); a future path filter on one would block docs PRs.
- **Strict mode** adds a merge from `main` when `main` has moved; accepted for correctness.
- **Exceptions**: the `guardrails-waiver` label and `GUARDRAILS_KILL_SWITCH` bypass the required check. Only the owner sets them; the owner's pre-merge check covers both.
- **Rollback**: revert the squash commit. Restore the previous ruleset configuration only if necessary, keeping every unaffected protection.

## 7. Success criteria

1. Ruleset requires the three checks in strict mode; private vulnerability reporting on; "Verify" output in the PR.
2. Checks 1–13 behave as expected.
3. `GITHUB_SETUP.md`, `GOVERNANCE_TOOLING.md`, `STORY_WORKFLOW.md`, PR template, `CHANGELOG.md` updated; #13, #14, #18 closed.
4. Committee `pr_review` session id and reviewed commit in the PR body.

---

## Verdict

**Verdict**: `REJECTED` (`METHODOLOGY_FLAW`) · **Date**: 2026-12-24 · **Committee session**: `69fbb62f` · **Meeting**: `meeting#276`

**Blockers**: B1 reviewed-commit rule unverifiable ("conflict-free merge"; evil merge, rebase, force push) and two conflicting invalidation rules in §3.c; B2 checks 1–13 insufficient (no non-sensitive control, no `reviewed at` format, waiver and kill-switch, rename or path-boundary cases; fragments, not the shipped workflow); B3 bypass mechanics undefined (kill-switch storage, triggers, skip versus in-job pass, no annotation), contradicting "no bypass"; B4 order of the §3.a settings change versus this PR unspecified; B5 the G3/G5 code of PR #13 is not in the dossier.

**Owner decision**: <accepted / waiver with reasons>
