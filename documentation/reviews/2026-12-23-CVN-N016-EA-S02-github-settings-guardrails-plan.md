# Plan — CVN-N016-EA-S02 — GitHub settings, CodeRabbit, governance wiring, observability probe passing

**Story**: `CVN-N016-EA-S02` · **wp**: `wp#278` · **Issue**: #4 · **Date**: 2026-12-24 · **Revision**: 4

**Previous reviews**: R1 session `b3d6904d` `REJECTED` (B1 → §3.f, B2 → §2 trigger and checks 26–28, M1 → §3.a, M2 → §5, M3 → §6); R3 session `69fbb62f` `REJECTED`, `meeting#276`: B1 reviewed commit → §3.d; B2 tests → §5; B3 bypass mechanics → §3.e; B4 sequencing → §3.g; B5 code not in the dossier → §3.b and §3.c.

## 1. Goal and scope

mcp-factory, a public repository of self-hosted MCP connectors, relies (ADR-0010) on the `guardrails` job (G1–G6), CI (`qa`, `repo-hygiene`), CodeRabbit and the owner's private governance tooling behind `make`.

**Delivers**: the remaining repository settings and their verification; the G3 and G5 logic moved into a tested script, with `deploy/`, a strict verdict check and a machine-checked reviewed commit; defined bypass mechanics; the owner's audited merge check; the governance documentation matching the wiring in place. **Out of scope**: the chores in PRs #12, #15, #16; any code in `core/` or `connectors/`.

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

The kill switch is a job-level `if: ${{ vars.GUARDRAILS_KILL_SWITCH != '1' }}`: the job is then skipped, and GitHub counts a skipped required check as passed, silently. Draft PR #13 (never reviewed) adds `deploy/` and a stricter G3; this Story absorbs it and replaces its code with §3.c.

## 3. Approach

**a. Settings (owner, GitHub UI)**: `protect-main` requires the status checks `qa`, `repo-hygiene` and `guardrails`, source GitHub Actions, "require branches to be up to date" on, bypass list empty. Enable private vulnerability reporting.

**b. Workflow**: one job `guardrails`, no job-level `if:`; `concurrency: guardrails-<PR number>`, `cancel-in-progress: true`, so the last body edit wins. The steps call `scripts/guardrails/check.sh <guard>`; G1, G2, G4 and G6 move into the script unchanged. Trigger stays `pull_request` (no `pull_request_target`: PR code never runs with base-repository rights). A manual re-run replays the old event payload, so the documented way to re-check is to edit the body.

**c. `scripts/guardrails/check.sh`** (bash, `set -euo pipefail`), the single source of the path lists:

- Changed files: `git diff --name-only --no-renames "$(git merge-base "$BASE_SHA" "$HEAD_SHA")" "$HEAD_SHA"`, so a rename lists both paths and a deletion is listed.
- `CODE_PATHS` (G3): `core/`, `connectors/`, `templates/`, `deploy/`, `Dockerfile`, `compose*.yml|yaml`, `.github/`, `scripts/guardrails/`, `scripts/tests/test_guardrails.py`.
- `SENSITIVE_PATHS` (G5): `core/{auth,config,observability,server,http}/`, `deploy/`, `Dockerfile`, `compose*`, `.github/`, `scripts/guardrails/`, `scripts/tests/test_guardrails.py`. `.github/` covers the workflows, the PR template and any future CODEOWNERS. Not included: `Makefile` and `.pre-commit-config.yaml` (they change how checks run, but `qa` output shows any weakening; reconsidered if one of them gains a gate) and `.governance.mk` (git-ignored, never in a PR). Patterns are anchored at `^` and end with `/` for folders, so `deployment/` or `core/authx/` do not match.
- G3: a dossier counts only if one line matches `^\*\*Verdict\*\*: (`PASSED`|PASSED)( |$)` and, on that line, `\*\*Committee session\*\*: `?[0-9a-f]{8}`?( |$)`. Lines inside HTML comments or fenced code blocks are stripped first; more than one `**Verdict**:` line fails.
- G5: comments and code blocks stripped; exactly one line must match `^(\*\*)?Committee session(\*\*)?: `?([0-9a-f]{8})`? \(reviewed at ([0-9a-f]{40})\)$`; then §3.d.

**d. Reviewed commit (replaces R3's two rules with one)**: *the committee's review covers the PR's sensitive-path diff at the reviewed commit; the PR may merge only while that diff is unchanged.* G5 checks it: the reviewed SHA must be an ancestor of `HEAD_SHA` (a rebase or force push makes it unreachable → fail), and

```bash
d() { git diff "$(git merge-base "$BASE_SHA" "$1")" "$1" -- $SENSITIVE_PATHSPEC | git patch-id --stable; }
[ "$(d "$REVIEWED")" = "$(d "$HEAD_SHA")" ]
```

A merge from `main` that does not touch the PR's sensitive hunks keeps the same patch id; an "evil merge", a later commit to a sensitive path, or a `main` change to the same hunks' context changes it and fails G5 until a new review. G5 still checks form, not the private session's existence or verdict (ADR-0012); that is the owner's check. The PR template and `STORY_WORKFLOW.md` state the rule once, in these words, and drop "any later implementation change invalidates the review".

**e. Bypass mechanics**:

- **Kill switch**: repository variable `GUARDRAILS_KILL_SWITCH=1`, set in Settings → Variables (admin only; never read from the PR). The first step reads it; if set, every guard is skipped *inside* the job, which passes with `::warning::guardrails disabled by kill switch` and a job-summary line. Used only as break-glass (§6); unset after the merge it was needed for.
- **Waiver**: label `guardrails-waiver` plus a non-empty `## Waiver` section with the reason; the aggregate passes with `::warning::` and a job-summary line naming the failed guards. G6 is never waived. `labeled`/`unlabeled` already trigger a run.
- Only the owner can set either (sole collaborator; variables need admin). "Verify" asserts it.
- Wording: the ruleset has **no bypass actor**; these two are gate-level exemptions, visible in the run, and covered by the owner check.

**f. Owner check, auditable**: before merging a PR that touches a sensitive path, the owner posts a PR comment `Owner check: session <8 hex>, Story <id>, verdict PASSED, reviewed at <sha>, guardrails diff read line by line` (the last item when `.github/` or `scripts/guardrails/` changed), and the squash commit message keeps the `Committee session` line. GitHub forbids approving one's own PR, so a CODEOWNERS approval cannot replace this in a one-person repository. `GITHUB_SETUP.md` and `STORY_WORKFLOW.md` describe G5 as "enforced form, machine-checked reviewed commit, owner attestation".

**g. Order**:

1. Open this PR; checks 1–25 run in CI and checks 26–33 on the PR (§5).
2. The owner exports the current ruleset JSON (rollback baseline, attached to the PR), then applies §3.a; the check names already exist from step 1.
3. Check 31 (merge blocked) and "Verify" are recorded on this PR.
4. Committee `pr_review`, owner check, merge.
5. Open PRs #12, #15, #16 then need a merge from `main` and a green `guardrails`; #13 is closed as absorbed.

**h. Documentation**: `GITHUB_SETUP.md` (settings, path lists by reference to the script, "Verify" section); `GOVERNANCE_TOOLING.md` (`make obs-check` needs the port-forward to the cluster's OTLP collector on port 4318, otherwise `stage=export`; the probe's service name in `.governance.mk` is `mcp-factory-governance`); `STORY_WORKFLOW.md`, PR template; `CLAUDE.md` step 8 (paths by reference to the script); `CHANGELOG.md`. Close #14 and #18, superseded by `make story-create` and by PR #19.

## 4. ADR check

ADR-0006: no dependency, Actions stay pinned; the script uses bash and git only. ADR-0009/0011: no address; "Verify" prints settings only. ADR-0010: required checks make the process enforceable. ADR-0012: this PR changes `.github/` and the gate itself, so it needs a committee `pr_review`, and G5 applies to it. ADR-0015 (on `main` since PR #11): `deploy/` becomes sensitive. No new ADR.

## 5. Test plan

**Committed harness**: `scripts/tests/test_guardrails.py` (standard library) builds a temporary git repository per case, runs `check.sh` with the case's env, and asserts the exit code. `make script-tests` runs it; the `repo-hygiene` job gains a `make script-tests` step, so the same cases block every PR.

| # | Case | Expected |
|---|---|---|
| 1 | docs-only change, no dossier, no session | G3, G5 pass |
| 2 | change under `deploy/`, no dossier | G3 fails |
| 3 | rename out of `deploy/`; deletion of a `deploy/` file | G3, G5 apply |
| 4 | `deployment/x`, `core/authx/x` | not sensitive |
| 5 | dossier `PASSED` + `**Committee session**: \`66f4efb3\`` | G3 passes |
| 6 | template line `PASSED \| REJECTED` with a real id | G3 fails |
| 7 | `PASSED` without id; `REJECTED` or `NOT PASSED` with id | G3 fails |
| 8 | G3 id upper-case; 7 hex; 9 hex | G3 fails |
| 9 | `PASSED` and id on different lines; two verdict lines | G3 fails |
| 10 | verdict line inside an HTML comment or code block | G3 fails |
| 11 | sensitive change, body without session | G5 fails |
| 12 | plain and bold label, valid id and reviewed SHA = HEAD | G5 passes |
| 13 | G5 id upper-case; 7 hex; 9 hex (three cases) | G5 fails |
| 14 | session without `(reviewed at <sha>)`; short or non-hex SHA | G5 fails |
| 15 | two session lines; session in a comment; unmodified template body | G5 fails |
| 16 | reviewed SHA not an ancestor (force push) | G5 fails |
| 17 | after review: commit to a non-sensitive path | G5 passes |
| 18 | after review: clean merge from `main` not touching sensitive paths | G5 passes |
| 19 | after review: commit to a sensitive path | G5 fails |
| 20 | after review: merge from `main` with a manual edit to a sensitive file | G5 fails |
| 21 | waiver label without `## Waiver`; with an empty section | fails |
| 22 | waiver label and reason, G3 failing | passes, warning |
| 23 | waiver with G6 failing | fails |
| 24 | kill switch set | passes, warning, summary line |
| 25 | kill switch unset | guards run |

**On this PR**, by body edits only unless stated:

| # | Action | Expected |
|---|---|---|
| 26 | opened without session | `guardrails` red (G5) |
| 27 | session and reviewed SHA added | new run, green |
| 28 | session removed, then restored | red, then green |
| 29 | three edits within seconds | earlier runs cancelled, last one decides |
| 30 | one commit to `scripts/guardrails/` after the review | red until a new review |
| 31 | after §3.a, with `guardrails` red | merge button blocked |
| 32 | after §3.a, `main` moved | "update branch" required |
| 33 | the G3 step on this PR's own dossier | green only once the verdict is filled |

"Verify" (read-only `gh api`): the exact required contexts `qa`, `repo-hygiene`, `guardrails` with the GitHub Actions source and `strict_required_status_checks_policy: true`; `bypass_actors` empty; private vulnerability reporting enabled; no repository variable `GUARDRAILS_KILL_SWITCH`; collaborators = the owner; the check-run names on this PR's head equal the required contexts. The owner re-runs it after any settings change.

## 6. Risks and rollback

- **Self-modifying gate**: under `pull_request`, this PR's own edited script decides its own check. Mitigation: the owner check reads the guardrails diff line by line; checks 1–25 are committed and run on every later PR.
- **Path filters**: the three jobs run on every PR; a future path filter on one would leave the required check pending.
- **Strict mode** adds a merge from `main` when `main` has moved; §3.d keeps the review valid when that merge does not touch the reviewed hunks.
- **False red blocks its own fix**: break-glass is the kill switch (in-job pass with warning), revert PR, unset the variable; documented in `GITHUB_SETUP.md`.
- **Dependabot**: no version-update configuration, so no routine Action-bump PRs; any future bump of a pinned Action touches `.github/` and needs a committee `pr_review`.
- **Rollback**: revert the squash commit; restore the ruleset from the exported JSON only if necessary, keeping every unaffected protection.

## 7. Success criteria

1. Ruleset requires the three checks in strict mode with no bypass actor; private vulnerability reporting on; "Verify" output and the ruleset baseline in the PR.
2. Checks 1–25 pass in CI through `make script-tests`; checks 26–33 behave as expected on this PR.
3. `GITHUB_SETUP.md`, `GOVERNANCE_TOOLING.md`, `STORY_WORKFLOW.md`, PR template, `CLAUDE.md`, `CHANGELOG.md` updated; #13, #14, #18 closed.
4. `make obs-check` passes with the service name `mcp-factory-governance`; its output line is in the PR.
5. Committee `pr_review` session and reviewed SHA in the PR body, G5 green on them, owner check comment posted before merge.

---

## Verdict

**Verdict**: `REJECTED` (`METHODOLOGY_FLAW`) · **Date**: 2026-12-24 · **Committee session**: `38509287` · **Meeting**: `meeting#277`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
