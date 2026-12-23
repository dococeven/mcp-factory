# Plan — CVN-N016-EA-S02 — GitHub settings, CodeRabbit, governance wiring, observability probe passing

**Story**: `CVN-N016-EA-S02` · **wp**: `wp#278` · **Issue**: #4 · **Date**: 2026-12-24 · **Revision**: 2

**Previous review**: revision 1 (digest `b7bed988…7f`), manual session `b3d6904d`, `REJECTED`, no meeting. B1 (G5 checks syntax, not validity) → §3.c owner check; B2 (body edit must re-run G5) → §3.c trigger, §5 checks 10–13; M1 → §3.a strict mode; M2 → §5 checks 8–9; M3 → §6.

## 1. Goal and scope

mcp-factory is a public repository producing small, self-hosted MCP servers ("connectors"). Its process (ADR-0010) relies on PR guardrails (Actions job `guardrails`, checks G1–G6), CI (`qa`, `repo-hygiene`), CodeRabbit, and the owner's private governance tooling reached through `make` targets.

**Delivers**: the remaining repository settings and their verification, the guardrails fix for `deploy/`, the owner's merge check for committee sessions, and the governance documentation matching the wiring in place. **Out of scope**: the chores in PRs #12, #15, #16; any code in `core/` or `connectors/`.

## 2. Current state (read on 2026-12-23 with `gh api`)

| Setting | State | Action |
|---|---|---|
| Merge: squash only, delete head branches | done | — |
| Ruleset on `main`: PR required, linear history, no force push, no deletion, squash only, no bypass | done | — |
| Ruleset: required status checks | **missing** — a PR can be merged with red or pending checks | owner adds them (§3.a) |
| Actions: SHA pinning required, `GITHUB_TOKEN` read-only, cannot approve PRs | done | — |
| Secret scanning, push protection, Dependabot alerts (no auto-PRs) | done | — |
| Private vulnerability reporting | **disabled** | owner enables |
| Labels `docs`, `chore`, `trivial`, `guardrails-waiver`; no secret; no variable | done | — |
| CodeRabbit installed | done (reviewed PR #20) | — |
| Governance wiring and `make obs-check` | done (PR #19); passes when the collector port-forward runs | document |

Changing rulesets and security settings is the owner's (skill standard, rule 4); this Story gives the exact values and checks the result read-only.

## 3. Approach

**a. Settings (owner, GitHub UI)**: `protect-main` ruleset requires `qa`, `repo-hygiene` and `guardrails`, source GitHub Actions, **"require branches to be up to date" on** (one developer, several independent PRs open: a PR is re-tested on the current `main` before merge), no bypass. Enable private vulnerability reporting.

**b. `documentation/process/GITHUB_SETUP.md`**: the required checks and strict mode; a "Verify" section with one read-only `gh api` command per setting and its expected value. Its output is the evidence in the PR.

**c. Guardrails (`.github/workflows/pr-workflow-guardrails.yml`)**, from draft PR #13, never reviewed:

- G3 and G5 add `deploy/` to their path lists (ADR-0015 puts the Helm chart and its NetworkPolicy there).
- G3 accepts a dossier only if its verdict line reads `PASSED` (not the template's `PASSED | REJECTED`) and carries an 8-hex committee session id on the same line.
- G5 accepts `Committee session: <8 hex>`, plain or bold, exactly 8 lower-case hex characters.
- **Trigger**: the workflow already runs on `edited` (`types: [opened, edited, synchronize, reopened, labeled, unlabeled]`), so adding the session id to the body re-runs G5 without a commit. Proved on this PR (§5, checks 10–13).
- **Split of responsibility (B1)**: G5 checks that a well-formed session id is present; it cannot check the session itself, which is private (ADR-0012). The owner checks the rest before merging a sensitive PR. Added to `STORY_WORKFLOW.md` (merge step) and as a checkbox in the PR template: *"Before merging a sensitive PR, the owner verifies that the referenced committee session exists, belongs to the same Story, has an accepted verdict and covers the current changes. Any later implementation change invalidates the review."*

**d. `documentation/process/GOVERNANCE_TOOLING.md`**: `make obs-check` needs the port-forward to the cluster's OTLP collector on port 4318 (otherwise `stage=export`); the probe's service name, set in the owner's `.governance.mk`, must be `mcp-factory-governance`.

**e. Housekeeping**: once checks 1–13 pass, close #13 (absorbed), #14 (interim procedure replaced by `make story-create` and `make story-import`) and #18 (previous probe, replaced in PR #19), each with a comment naming this Story.

`CHANGELOG.md` and the Story file are updated.

## 4. ADR check

ADR-0006: no dependency, Actions stay pinned. ADR-0009/0011: no address; the verification prints settings only. ADR-0010: required checks make the process enforceable. ADR-0012: this PR changes `.github/workflows/`, so it needs a committee `pr_review` (G5 applies to itself); the session content stays private, hence the owner check. ADR-0015: `deploy/` becomes sensitive. No new ADR.

## 5. Test plan

One-off runs of the G3 and G5 shell fragments on sample inputs, recorded in the PR:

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

- **Required checks and path filters**: the three jobs run on every PR today (seen on #20 and #24); a future path filter on one of them would block docs PRs.
- **Strict mode** adds a merge from `main` when `main` has moved; accepted for correctness.
- **Rollback**: revert the squash commit. Restore the previous ruleset configuration only if necessary, keeping every unaffected protection.

## 7. Success criteria

1. Ruleset requires the three checks in strict mode; private vulnerability reporting on; "Verify" output in the PR.
2. Checks 1–13 behave as expected.
3. `GITHUB_SETUP.md`, `GOVERNANCE_TOOLING.md`, `STORY_WORKFLOW.md`, PR template, `CHANGELOG.md` updated; #13, #14, #18 closed.
4. Committee `pr_review` session id in the PR body, checked by the owner before merge.

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
