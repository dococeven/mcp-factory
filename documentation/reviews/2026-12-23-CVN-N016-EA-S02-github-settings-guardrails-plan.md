# Plan — CVN-N016-EA-S02 — GitHub settings, CodeRabbit, governance wiring, observability probe passing

**Story**: `CVN-N016-EA-S02` · **wp**: `wp#278` · **Issue**: #4 · **Date**: 2026-12-24 · **Revision**: 5

**Previous reviews**: R1 session `b3d6904d` `REJECTED`; R3 session `69fbb62f` `REJECTED`, `meeting#276`; R4 session `38509287` `REJECTED`, `meeting#277`. R5 is a simplification decided by the owner after R4: the reviewed-diff equivalence (`patch-id`, merge-base, sensitive pathspec) is replaced by exact equality with the reviewed head (§3.d; R4 B1, B4, B5); CI calls the guardrails tests directly, not through `make` (§3.b; R4 B2); aggregation, waiver and kill switch are decided in the script (§3.e; R4 B3); G3 dossier selection is specified by behaviour and tests, its code is reviewed in the PR (§3.c; R4 B6); the order of settings and checks is corrected (§3.g).

## 1. Goal and scope

mcp-factory, a public repository of self-hosted MCP connectors, relies (ADR-0010) on the `guardrails` job (G1–G6), CI (`qa`, `repo-hygiene`), CodeRabbit and the owner's private governance tooling behind `make`.

**Delivers**: the remaining repository settings and their verification; the G3 and G5 logic moved into a tested script, with `deploy/`, a strict verdict check and an exact reviewed-commit check; defined bypass mechanics; the owner's audited merge check; the governance documentation matching the wiring in place. **Out of scope**: the chores in PRs #12, #15, #16; any code in `core/` or `connectors/`.

## 2. Current state (read on 2026-12-24 with `gh api`)

Already in place: squash-only merges with head branches deleted; a `main` ruleset requiring a PR, linear history, no force push, no deletion, no bypass actor; SHA-pinned Actions, read-only `GITHUB_TOKEN`; secret scanning, push protection, Dependabot alerts (no version-update configuration); the four labels; one collaborator (the owner); no secret, no repository variable; CodeRabbit; the governance wiring (PR #19). **Missing**: required status checks and private vulnerability reporting. The owner changes settings (skill standard, rule 4); this Story gives the values and verifies them read-only.

The guardrails workflow (`.github/workflows/pr-workflow-guardrails.yml`) runs on `pull_request` with `types: [opened, edited, synchronize, reopened, labeled, unlabeled]`, permissions `contents: read`, `pull-requests: read`, and passes the title, body and labels through `env:` (never `${{ }}` inside `run:`). Each guard G1–G6 is a step with `continue-on-error`; an aggregate step fails the job if one failed, unless the PR has the `guardrails-waiver` label and a `## Waiver` section (G6 cannot be waived). Today:

```bash
# G3, plan dossier required for these paths
grep -E '^(core/|connectors/|templates/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
grep -qE '^\*\*Verdict\*\*: `?PASSED' "$dossier"          # also matches the template's `PASSED | REJECTED`
# G5, committee session required for these paths
grep -qE '^(core/(auth|config|observability|server|http)/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
printf '%s' "$PR_BODY" | grep -qiE 'Committee session.*[0-9a-f]{8}'   # any 8 hex later on the line
```

The kill switch is a job-level `if: ${{ vars.GUARDRAILS_KILL_SWITCH != '1' }}`: the job is then skipped, and GitHub counts a skipped required check as passed, silently. Draft PR #13 (never reviewed) adds `deploy/` and a stricter G3; this Story absorbs it (§3.c).

## 3. Approach

**a. Settings (owner, GitHub UI)**: `protect-main` requires the status checks `qa`, `repo-hygiene` and `guardrails`, source GitHub Actions, "require branches to be up to date" on, bypass list empty. Enable private vulnerability reporting.

**b. Workflows**:

- `guardrails`: one job, no job-level `if:`; `concurrency: guardrails-<PR number>`, `cancel-in-progress: true`, so the last body edit wins. Trigger stays `pull_request` (no `pull_request_target`: PR code never runs with base-repository rights). The workflow only supplies inputs and calls `scripts/guardrails/check.sh`: checkout pinned by SHA with `fetch-depth: 0` and `persist-credentials: false`; `env:` sets `BASE_SHA` and `HEAD_SHA` from `github.event.pull_request.base.sha` and `.head.sha`, the title, body and labels from the same event, and `KILL_SWITCH` from `vars.GUARDRAILS_KILL_SWITCH`. A manual re-run replays the old event payload; the documented way to re-check is to edit the body.
- `repo-hygiene` (CI) gains a step `python3 scripts/tests/test_guardrails.py`, called directly so that the `Makefile` stays out of the chain of trust; `make script-tests` remains for local use.

**c. `scripts/guardrails/check.sh`** (bash, `set -euo pipefail`; G1, G2, G4, G6 move in unchanged), the single source of the path lists:

- Changed files: `git diff --name-only --no-renames "$BASE_SHA"..."$HEAD_SHA"` (three dots: the PR's own changes); a rename lists both paths, a deletion is listed.
- `CODE_PATHS` (G3): `core/`, `connectors/`, `templates/`, `deploy/`, `Dockerfile`, `compose*.yml|yaml`, `.github/`, `scripts/guardrails/`, `scripts/tests/test_guardrails.py`.
- `SENSITIVE_PATHS` (G5): `core/{auth,config,observability,server,http}/`, `deploy/`, `Dockerfile`, `compose*`, `.github/`, `scripts/guardrails/`, `scripts/tests/test_guardrails.py`. Patterns are anchored at `^` and folders end with `/`, so `deployment/` or `core/authx/` do not match.
- **G3, by behaviour**: it resolves exactly one plan dossier for the PR's Story (`documentation/reviews/*-<story id>-*-plan.md`, in the diff or named in the body). Missing, ambiguous or other-Story dossiers fail. The dossier passes only if its single `**Verdict**:` line reads `PASSED` and carries `**Committee session**: <8 lower-case hex>` on the same line. Markers inside HTML comments or fenced code blocks do not count. The implementation and its negative tests are reviewed in the PR.
- **G5**: exactly one body line, outside comments and code blocks, of the form `Committee session: <8 lower-case hex> (reviewed at <40 hex>)`, label plain or bold; then §3.d.

**d. Reviewed commit**: *a committee review is valid only for the exact PR head commit reviewed. Any later commit, including a merge from `main`, requires a new review. Editing the PR body does not invalidate the review.* G5 checks it:

```bash
[ "$REVIEWED_SHA" = "$HEAD_SHA" ] || { echo "::error::G5 - committee review is stale (reviewed $REVIEWED_SHA, head $HEAD_SHA)"; exit 1; }
```

The `pr_review` dossier is committed before the review; its verdict is then recorded in the PR body only, with no new commit (the `committee-review` skill, step 6, is adjusted accordingly). G5 checks form and freshness, not the private session's existence or verdict (ADR-0012): that stays the owner's check. The PR template and `STORY_WORKFLOW.md` state this rule in these words.

**e. Decisions in the script**: the aggregate decision, the waiver validation and the kill-switch handling live in `check.sh` and are exercised directly by the committed tests; the workflow does not decide.

- **Kill switch**: repository variable `GUARDRAILS_KILL_SWITCH=1` (Settings → Variables, admin only, never read from the PR). If set, the guards are skipped inside the job, which passes with `::warning::guardrails disabled by kill switch` and a job-summary line. Break-glass only (§6); unset after use.
- **Waiver**: label `guardrails-waiver` plus a non-empty `## Waiver` section; the job passes with `::warning::` and a summary line naming the failed guards. G6 is never waived. `labeled`/`unlabeled` already trigger a run.
- Only the owner can set either (sole collaborator; variables need admin); "Verify" asserts it. The ruleset has **no bypass actor**; these two are gate-level exemptions, visible in the run and covered by the owner check.

**f. Owner check** (unchanged in substance): before merging a sensitive PR, the owner verifies that the session exists, belongs to the same Story and has an accepted verdict, and posts a PR comment `Owner check: session <8 hex>, Story <id>, verdict PASSED, reviewed at <sha>` (plus "guardrails diff read line by line" when `.github/` or `scripts/guardrails/` changed). The squash commit message keeps the `Committee session` line. A CODEOWNERS approval cannot replace this: GitHub forbids approving one's own PR.

**g. Order**:

1. Local and CI tests: tests 1–18 (§5) pass in `repo-hygiene` on this PR.
2. The owner exports the current ruleset JSON (rollback baseline, attached to the PR) and applies §3.a.
3. Protection and G5 checks 19–23 on this PR, with a session id marked as test data in the body, removed afterwards.
4. Committee `pr_review` of the final head; verdict and reviewed SHA in the body.
5. Owner check, merge. Open PRs #12, #15, #16 then need a merge from `main` and a green `guardrails`.

**h. Documentation**: `GITHUB_SETUP.md` (settings, path lists by reference to the script, "Verify", break-glass); `GOVERNANCE_TOOLING.md` (`make obs-check` needs the port-forward to the cluster's OTLP collector on port 4318, otherwise `stage=export`; the probe's service name in `.governance.mk` is `mcp-factory-governance`); `STORY_WORKFLOW.md`, PR template, `committee-review` skill step 6; `CLAUDE.md` step 8 (paths by reference to the script); `CHANGELOG.md`. Close #13 (absorbed), #14 and #18 (superseded by `make story-create` and PR #19).

## 4. ADR check

ADR-0006: no dependency, Actions stay pinned; the script uses bash and git only. ADR-0009/0011: no address; "Verify" prints settings only. ADR-0010: required checks make the process enforceable. ADR-0012: this PR changes `.github/` and the gate itself, so it needs a committee `pr_review`, and G5 applies to it. ADR-0015 (on `main` since PR #11): `deploy/` becomes sensitive. No new ADR, dependency or review mechanism.

## 5. Test plan

**Committed harness** `scripts/tests/test_guardrails.py` (standard library): one temporary git repository per case, runs `check.sh` with the case's env, asserts the exit code and, for exemptions, the warning. Variants (case, length, plain or bold) are parameterised within a row.

| # | Case | Expected |
|---|---|---|
| 1 | docs-only change, no dossier, no session | pass |
| 2 | change under `deploy/`, no dossier | G3 fails |
| 3 | rename out of `deploy/`; deletion of a `deploy/` file | G3 and G5 apply |
| 4 | `deployment/x`, `core/authx/x` | not code, not sensitive |
| 5 | one dossier of the Story, `PASSED` with a valid session | G3 passes |
| 6 | no dossier; two dossiers; dossier of another Story | G3 fails |
| 7 | template line `PASSED \| REJECTED`; `REJECTED`, `NOT PASSED`; `PASSED` without id | G3 fails |
| 8 | id upper-case, 7 or 9 hex; `PASSED` and id on different lines; two verdict lines | G3 fails |
| 9 | verdict line only inside an HTML comment or a code block | G3 fails |
| 10 | sensitive change, body without session | G5 fails |
| 11 | valid session, reviewed SHA = head, label plain or bold | G5 passes |
| 12 | id upper-case, 7 or 9 hex; no `(reviewed at …)`; short or non-hex SHA | G5 fails |
| 13 | two session lines; session only in a comment; unmodified template body | G5 fails |
| 14 | reviewed SHA = an earlier commit (later commit or merge from `main`) | G5 fails, "stale" |
| 15 | body edited after the review, head unchanged | G5 passes |
| 16 | waiver label without `## Waiver`, or with an empty section; waiver with G6 failing | fails |
| 17 | waiver label and reason, G3 failing | passes, warning |
| 18 | kill switch set; unset | passes with warning and summary line; guards run |

**On this PR**, after step 2 of §3.g, by body edits only:

| # | Action | Expected |
|---|---|---|
| 19 | no session in the body | `guardrails` red (G5); merge button blocked |
| 20 | test session with reviewed SHA = head added | new run, green |
| 21 | test session removed, then restored | red, then green |
| 22 | three edits within seconds | earlier runs cancelled, last one decides |
| 23 | `main` moved | "update branch" required; after it, G5 red ("stale") |

"Verify" (read-only `gh api`): the exact required contexts `qa`, `repo-hygiene`, `guardrails`, source GitHub Actions, `strict_required_status_checks_policy: true`; `bypass_actors` empty; private vulnerability reporting enabled; no variable `GUARDRAILS_KILL_SWITCH`; collaborators = the owner; the check-run names on this PR's head equal the required contexts. The owner re-runs it after any settings change.

## 6. Risks and rollback

- **Re-review after every merge from `main`**: exact head equality plus strict mode means a new `pr_review` whenever `main` moves before merge. Accepted: one active Story at a time, one developer.
- **Self-modifying gate**: under `pull_request`, this PR's own edited script decides its own check. Mitigation: the owner reads the guardrails diff line by line; tests 1–18 then run on every later PR.
- **False red blocks its own fix**: break-glass is the kill switch (in-job pass with warning), revert PR, unset the variable; documented in `GITHUB_SETUP.md`. Waiver and kill switch are set by the owner only and covered by the owner check.
- **Rollback**: revert the squash commit; restore the ruleset from the exported JSON only if necessary, keeping every unaffected protection.

## 7. Success criteria

1. Ruleset requires the three checks in strict mode with no bypass actor; private vulnerability reporting on; "Verify" output and the ruleset baseline in the PR.
2. Tests 1–18 pass in `repo-hygiene`; checks 19–23 behave as expected on this PR.
3. `GITHUB_SETUP.md`, `GOVERNANCE_TOOLING.md`, `STORY_WORKFLOW.md`, PR template, `committee-review` skill, `CLAUDE.md`, `CHANGELOG.md` updated; #13, #14, #18 closed.
4. `make obs-check` passes with the service name `mcp-factory-governance`; its output line is in the PR.
5. Committee `pr_review` session and reviewed SHA (= final head) in the PR body, G5 green on them, owner check comment posted before merge.

---

## Verdict

**Verdict**: `PASSED` · **Date**: 2026-12-24 · **Committee session**: `ea22fbe1` · **Meeting**: None

**Blockers**: None.

**Owner decision**: accepted. `ea22fbe1` is the id of the owner's independent manual review of revision 5, following automated committee sessions `69fbb62f` and `38509287`; it is not recorded in the automated committee system, and no meeting was held. Two corrections are applied at implementation, with no new revision: M1, test 4 expects `core/authx/x` to be code (G3) but not sensitive (G5), and `deployment/x` neither; M2, GitHub does not guarantee that concurrent runs finish in event order, so §3.b and check 22 check the final result against the current PR body, and the owner makes a last explicit body edit and waits for its run before merging when in doubt.

**Exception (owner, 2026-12-24)**: for `CVN-N016-EA-S02` only, the owner accepts the manual review `ea22fbe1` as the plan review although it is not logged as a meeting, which `STORY_WORKFLOW.md` and ADR-0012 otherwise require. It sets no precedent: later plan reviews are logged as meetings.
