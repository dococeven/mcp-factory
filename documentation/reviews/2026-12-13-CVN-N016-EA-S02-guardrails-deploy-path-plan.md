# Plan — CVN-N016-EA-S02 — Guardrails: `deploy/` as a code and sensitive path, and a strict G3 verdict check

**Story**: `CVN-N016-EA-S02` (GitHub settings, CodeRabbit, governance wiring) · **wp**: `wp#278` · **Issue**: #4 · **PR**: #13 · **Date**: 2026-12-13

## 1. Goal and scope

**Context.** The repository is public and produces small remote MCP servers ("connectors"). Every change reaches `main` through a pull request. A GitHub Actions workflow, "PR workflow guardrails", checks each pull request with six guards:

| Guard | Checks |
|---|---|
| G1 | The PR title is a conventional commit |
| G2 | The PR references a Story id, unless labelled `docs`, `chore` or `trivial` |
| G3 | A PR that changes code or infrastructure paths includes, or references in its body, a plan dossier whose verdict line reads `PASSED` |
| G4 | A dependency change is justified in the PR body |
| G5 | A PR that changes security-sensitive paths carries a `Committee session: <8 hex>` line, the id of an expert-committee `pr_review` |
| G6 | The PR contains no link to the private tracker |

Each guard step runs with `continue-on-error`; a final step aggregates the outcomes and fails the job if any guard failed, unless the PR carries the `guardrails-waiver` label and a `## Waiver` section (G6 cannot be waived).

**Problem.** ADR-0015 (pull request #11, not merged yet) moves deployment to a Kubernetes cluster and puts a generic Helm chart under `deploy/chart/`. That chart carries the isolation controls of the deployment: a default-deny NetworkPolicy and its three allowances, the pod security context, and the routing that keeps the health endpoint private. Today G3 and G5 do not match `deploy/`, so a change to the chart could reach `main` with neither a plan dossier nor a committee review. ADR-0015 invariant 11, added in #11, states that `deploy/` is a sensitive path for ADR-0010 invariant 3 (plan dossier) and ADR-0012 invariant 3 (committee `pr_review`), checked by G3 and G5.

**In scope.**
- Add `deploy/` to the path pattern of G3 and of G5.
- List `deploy/` in step 8 of `CLAUDE.md` (the development process), among the paths reviewed by the committee.
- Make G3 accept only a filled verdict line: `PASSED` and, on the same line, the 8-hex committee session id, so that a dossier copied from the template with its verdict left unfilled no longer passes (section 2, fact 5), and neither does a hand-typed `PASSED` without a session.
- Make G5 apply the same id rule to the PR body: the session id must be exactly 8 lower-case hex characters right after the `Committee session` label.
- One line in `CHANGELOG.md`.

**Out of scope** (not part of this change; the first two are questions in section 9):
- Other paths that are not gated today (`scripts/`, `.claude/hooks/`, `Makefile`, `.pre-commit-config.yaml`).
- Making the guardrails a required status check on `main` (a repository setting, not a file).
- Editing the invariants of ADR-0010 and ADR-0012 themselves: the owner chose to record the rule as ADR-0015 invariant 11 rather than edit active invariants of other ADRs.

## 2. Verified facts

**Confirmed (checked on 2026-12-13):**

1. **Pattern behaviour.** With the new patterns, checked locally with `grep -E` on file names: `deploy/chart/templates/networkpolicy.yaml` matches G3 and G5; `documentation/x.md` matches neither; `core/auth/a.ts` still matches both.
2. **The PR's own run.** On #13 the guardrails job reported `G1=success G2=success G3=failure G4=success G5=failure G6=success` and failed. That is the expected result: the PR changes `.github/workflows/`, which both guards already covered, and it had neither a dossier nor a committee session. It was the first run in this repository where G3 and G5 failed on a real pull request; each printed its error annotation and the aggregate step failed the job.
3. **Duplicate runs.** Opening a PR with a label triggers the workflow twice (`opened` and `labeled` events); both runs give the same result.
4. **Not enforced on `main`.** The repository ruleset on `main` requires a pull request, squash merge and linear history, and lists **no required status checks** (read through the GitHub API). A failing guardrails job therefore does not block a merge today; only the owner's review does.
5. **G3 accepts an unfilled dossier.** G3 accepts a dossier when a line matches `^\*\*Verdict\*\*: \`?PASSED`. The placeholder line of the dossier template, `**Verdict**: \`PASSED | REJECTED\` · …`, matches that pattern. A dossier copied from the template with its verdict block left unfilled therefore passes G3. This change fixes it (section 3).
6. **`deploy/` does not exist yet** on `main`; the first chart arrives with Story `CVN-N016-EA-S04` (feasibility on the cluster).

**Assumed (from GitHub's documentation, not re-read today):** for a `pull_request` event from a branch of the same repository, the workflow file is taken from the pull request's merge commit, so a PR that edits the guardrails is checked by its own edited version. Consequence: a PR could weaken G3 or G5 and pass them in the same run. Fact 2 does not distinguish old and new patterns, because `.github/workflows/` was already gated.

**Could not verify:** nothing else is relied on.

## 3. Approach

The code change is in `.github/workflows/pr-workflow-guardrails.yml`. First, `deploy/` is added to the path patterns:

```diff
 # G3
-grep -E '^(core/|connectors/|templates/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
+grep -E '^(core/|connectors/|templates/|deploy/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
 # G5
-grep -qE '^(core/(auth|config|observability|server|http)/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
+grep -qE '^(core/(auth|config|observability|server|http)/|deploy/|Dockerfile|compose.*\.ya?ml|\.github/workflows/)'
```

Second, G3's verdict check (used for a dossier in the diff and for one referenced in the PR body) becomes one function that accepts only a filled line, `PASSED` with the committee session id on the same line, as ADR-0012 invariant 1 requires of every verdict block:

```diff
-grep -qE '^\*\*Verdict\*\*: `?PASSED' "$d"
+verdict_ok() {
+  grep -E '^\*\*Verdict\*\*: (`PASSED`|PASSED)([[:space:]]|$)' "$1" 2>/dev/null \
+    | grep -qE '\*\*Committee session\*\*: `?[0-9a-f]{8}`?([[:space:]]|$)'
+}
```

Checked locally on ten verdict lines. Accepted: `` `PASSED` `` or `PASSED` with a session id such as `` `a1b2c3d4` ``. Rejected: `PASSED` with no session, with `—`, with the template's `` `<8 hex>` ``, with 6 or 9 hex characters, with upper-case hex (session ids are always lower-case); `REJECTED` or the template placeholder `` `PASSED | REJECTED` `` even with a session id. The G3 step was also run locally under `bash -e`, as GitHub Actions runs it, against this branch: it fails with this dossier at `PENDING`, with `PASSED` and no session, and with the template placeholder, and passes with `PASSED` and a session id.

What the check still cannot prove is that the session exists: a person can type an id by hand. It removes the accidental case and makes the deliberate one visible in the diff.

Third, G5 applies the same id rule to the PR body. Its old check, case-insensitive `Committee session.*[0-9a-f]{8}`, accepted any 8 hex characters anywhere after the label on the same line: `Committee session pending; see commit deadbeefcafe0123` passed. The label may be written plain, as in ADR-0012, or bold, as in the PR template:

```diff
-grep -qiE 'Committee session.*[0-9a-f]{8}'
+grep -qE '(\*\*)?Committee session(\*\*)?: `?[0-9a-f]{8}`?([[:space:]]|$)'
```

Checked locally on eleven PR-body lines: accepted are `` - **Committee session**: `a1b2c3d4` ``, `Committee session: a1b2c3d4` and a full body containing the first; rejected are the template's `` `<8 hex>` ``, `pending`, `n/a`, upper-case, 9 or 6 hex characters, a lower-case label, and the stray-hex line above. The G5 step run locally under `bash -e` against this branch passes only the body with a real id.

Fourth, in `CLAUDE.md`, step 8:

```diff
-PRs touching `core/auth/`, `core/config/`, `core/observability/`, the Dockerfile, the compose file or `.github/workflows/` are also submitted to the committee in `pr_review`
+PRs touching `core/auth/`, `core/config/`, `core/observability/`, `deploy/`, the Dockerfile, the compose file or `.github/workflows/` are also submitted to the committee in `pr_review`
```

**Why the whole of `deploy/`, in both guards.** The chart is small and almost every file in it is a security control: the NetworkPolicy, the security context, the Service and Ingress that decide what is routed from the internet. Telling the "sensitive" chart files apart from the rest would be error-prone and would change as the chart grows. Gating the whole folder costs a dossier and a committee session per chart change, and chart changes should be rare once Story S04 is done.

**Why the patterns stay inline.** The path lists are duplicated: G3, G5, `CLAUDE.md` step 8, ADR-0010 invariant 3, ADR-0012 invariant 3, and now ADR-0015 invariant 11. Moving them into one file read by the workflow would remove the duplication, but it would also make the workflow read a list that a PR can edit in the same run (see the assumed fact in section 2). This change keeps the existing structure and adds one entry; single-sourcing is question 3 in section 9.

**Order of merge.** This PR depends on #11, which adds ADR-0015 and its invariant 11. Merged alone, it would enforce a rule that no ADR states yet.

## 4. ADR check

| ADR | Relevant invariant | How it is respected |
|---|---|---|
| ADR-0006 | Third-party actions pinned by commit SHA; no `packages: write` or `id-token: write`; no publish step | No action, permission or step is added or changed |
| ADR-0010 | Inv. 3: a PR changing the Dockerfile, the compose file, `.github/workflows/`, `core/` or `connectors/` carries a plan dossier with `PASSED` | This PR changes `.github/workflows/`; this dossier is its plan. G3 will pass only once the verdict below reads `PASSED` |
| ADR-0011 | No tracker address anywhere; the workflow never contacts the tracker and uses no secret | No secret, no network call, no address added |
| ADR-0012 | Inv. 3: PRs touching sensitive paths carry a `pr_review` session id | Applies to this PR (workflow change); the session id goes in the PR body |
| ADR-0015 | Inv. 11: `deploy/` needs a dossier and a `pr_review`, checked by G3 and G5 | This change is the enforcement of that invariant |

No new ADR is needed. ADR-0015 invariant 11 already records the decision.

## 5. Dependencies

None.

## 6. Risks and rollback

- **Cost and delay.** Every chart change needs a dossier and a committee session. Accepted: the chart is the deployment's isolation boundary.
- **False confidence.** The guardrails are not required checks on `main` (fact 4): until they are, this change makes `deploy/` *flagged* rather than *protected*. G3 checks that a session id is written, not that the session exists.
- **Self-modification.** A PR can edit the guardrails and be checked by its own version (assumed fact). The workflow-path gate in G3 and G5 is the only control, and it relies on the owner reading the diff.
- **Drift between the copies of the path list** (section 3).
- **Rollback.** Revert the PR; the previous patterns return.

## 7. Test plan

- Local pattern checks (fact 1 and the verdict lines in section 3), already done.
- On #13 itself, before merge: G3 passes only after this dossier's verdict line reads `PASSED`; G5 passes only after the PR body carries the `pr_review` session id.
- After merge, the first PR that adds `deploy/` (Story S04) must fail G3 and G5 until it has its own dossier and session. A throwaway PR that touches only `deploy/` and is closed unmerged can confirm this earlier, if the owner wants it.

## 8. Success criteria

1. A PR that changes only files under `deploy/` fails G3 without a `PASSED` dossier and fails G5 without a committee session line.
2. A dossier whose verdict line is still the template placeholder, `PENDING`, or `PASSED` without a committee session id does not satisfy G3.
3. A PR body whose `Committee session` line has no 8-hex lower-case id right after the label does not satisfy G5.
4. PRs that do not touch `deploy/` see no change in any guard's result, apart from the stricter session-id checks.
5. `CLAUDE.md` step 8 and ADR-0015 invariant 11 list the same paths as G5 for `deploy/`.

## 9. Questions for the owner

Decided on 2026-12-13: the change is attached to `CVN-N016-EA-S02`; the G3 verdict check is fixed in this PR and also requires the committee session id on the verdict line.

1. **Single source for the path lists** (section 3): worth a separate change, given that it makes the workflow read a list a PR can edit?
2. **Other ungated paths.** `scripts/` (including the wrapper that runs the private governance tooling), `.claude/hooks/`, the `Makefile` and `.pre-commit-config.yaml` run code on the owner's machine and are not gated by G3 or G5. Gate them, and in which guard?
3. **Required checks.** Add `guardrails`, `qa` and `repo-hygiene` as required status checks of the `main` ruleset, so that a failing guard blocks a merge?

### Decisions submitted to the committee

1. Is gating the whole of `deploy/` with both G3 and G5 proportionate, or should G5 cover only part of it?
2. Is it acceptable to merge this change while the guardrails are not required checks on `main` (fact 4), or should that be a precondition? Is a verdict check that requires `PASSED` and a written session id, without proving the session exists, sufficient?
3. Is the self-modification risk (a PR checked by its own edited guardrails) acceptable as is for a single-owner repository, and if not, what control is proportionate?

---

## Verdict

**Verdict**: `PENDING` · **Date**: — · **Committee session**: — · **Meeting**: —

**Blockers**: not reviewed yet. The committee is not available for this repository (no mcp-factory context, no security expert) and the governance skills stop until the observability probe exists (ADR-0013).

**Owner decision**: —
