# Plan — CVN-N016-EA-S02 — GitHub settings, CodeRabbit, governance wiring, observability probe passing

**Story**: `CVN-N016-EA-S02` · **wp**: `wp#278` · **Issue**: #4 · **Date**: 2026-12-23 · **Revision**: 1

## 1. Goal and scope

mcp-factory is a public repository producing small, self-hosted MCP servers ("connectors"). Its process (ADR-0010) relies on PR guardrails (GitHub Actions job `guardrails`, checks G1–G6), CI (`qa`, `repo-hygiene`), CodeRabbit, and the owner's private governance tooling reached through `make` targets.

**Delivers**: the remaining repository settings, a verification of all of them, the guardrails fix for `deploy/`, and the governance documentation matching the wiring now in place. **Out of scope**: the chores in PRs #12, #15 and #16 (independent, reviewed on their own); any code in `core/` or `connectors/`.

## 2. Current state (read on 2026-12-23 with `gh api`)

| Setting | State | Action |
|---|---|---|
| Merge: squash only, delete head branches | done | — |
| Ruleset on `main`: PR required, linear history, no force push, no deletion, squash only, no bypass | done | — |
| Ruleset: required status checks | **missing** — a PR could be merged with red or pending checks | owner adds `qa`, `repo-hygiene`, `guardrails` |
| Actions: SHA pinning required, `GITHUB_TOKEN` read-only, cannot approve PRs | done | — |
| Secret scanning, push protection, Dependabot alerts (no auto-PRs) | done | — |
| Private vulnerability reporting | **disabled** | owner enables |
| Labels `docs`, `chore`, `trivial`, `guardrails-waiver`; no secret; no variable | done | — |
| CodeRabbit installed | done (reviewed PR #20) | — |
| Governance wiring and `make obs-check` | done (PR #19); probe passes when the collector port-forward runs | document |

Changing rulesets and security settings is the owner's (skill standard, rule 4); this Story gives the exact values and checks the result read-only.

## 3. Approach

**a. Settings (owner, in the GitHub UI)**: add the three required status checks to the `protect-main` ruleset ("require branches to be up to date" off, so that a merge from `main` is not forced on every PR); enable private vulnerability reporting.

**b. `documentation/process/GITHUB_SETUP.md`**: add the required checks and a "Verify" section: one read-only `gh api` command per setting with its expected value (ruleset rules, merge options, Actions permissions, security features, labels, secrets count). Run after any change; its output is the evidence in the PR.

**c. Guardrails (`.github/workflows/pr-workflow-guardrails.yml`)**, taken from draft PR #13, never reviewed:

- G3 and G5 add `deploy/` to their path lists: ADR-0015 puts the Helm chart and its NetworkPolicy there, so a change to namespace isolation must carry a plan and a committee review.
- G3 accepts a dossier only if its verdict line reads `PASSED` (not the template's `PASSED | REJECTED`) and carries an 8-hex committee session id on the same line.
- G5 accepts `Committee session: <8 hex>` written plain or bold, lower-case hex only.

**d. `documentation/process/GOVERNANCE_TOOLING.md`**: `make obs-check` needs the port-forward to the cluster's OTLP collector on port 4318; without it the probe fails at `stage=export`. The probe's service name is set in the owner's `.governance.mk` and must name this project (`mcp-factory-governance`), not another one.

**e. Housekeeping**: close #13 (absorbed here), #14 (its interim procedure is obsolete: `make story-create` and `make story-import` replace it) and #18 (documents the previous probe, replaced in PR #19), each with a comment naming this Story.

`CHANGELOG.md` and the Story file are updated.

## 4. ADR check

ADR-0006: no dependency, Actions stay pinned by SHA. ADR-0009/0011: no address, the verification prints settings only. ADR-0010: the required checks make the process enforceable. ADR-0012: this PR changes `.github/workflows/`, so it needs a committee `pr_review` (G5 applies to itself). ADR-0015: `deploy/` becomes a sensitive path. No new ADR.

## 5. Test plan

Guardrails, by one-off runs of the G3 and G5 shell fragments on sample inputs (recorded in the PR):

| # | Input | Expected |
|---|---|---|
| 1 | change under `deploy/`, no dossier | G3 fails |
| 2 | dossier with the template line `PASSED \| REJECTED` | G3 fails |
| 3 | dossier `PASSED` without session id | G3 fails |
| 4 | dossier `PASSED` with `Committee session: \`66f4efb3\`` | G3 passes |
| 5 | change under `deploy/`, body without session | G5 fails |
| 6 | body `**Committee session**: \`1a2b3c4d\`` | G5 passes |
| 7 | body with an upper-case or 7-character id | G5 fails |

On the PR itself: G3 passes (this dossier, once `PASSED`), G5 passes once the `pr_review` session id is in the body. Settings: the "Verify" commands return the expected values after the owner's changes; a test PR with a failing check shows the merge button blocked.

## 6. Risks

- **Required checks block a PR whose workflow does not run** (for example a docs-only PR if a job is path-filtered). The three jobs run on every PR today; checked on PRs #20 and #24.
- **G3 stricter**: the S01 dossier already has the filled form; older dossiers are not re-checked (G3 reads only the PR's diff and body).
- **Rollback**: revert the squash commit; the owner removes the required checks.

## 7. Success criteria

1. Ruleset requires `qa`, `repo-hygiene`, `guardrails`; private vulnerability reporting enabled; verification output in the PR.
2. Checks 1–7 behave as expected.
3. `GITHUB_SETUP.md`, `GOVERNANCE_TOOLING.md`, `CHANGELOG.md` updated; #13, #14, #18 closed.
4. Committee `pr_review` session id in the PR body.

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
