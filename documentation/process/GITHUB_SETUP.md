# GitHub repository setup (owner)

These settings cannot be committed. The owner changes them in the GitHub UI; the last section checks, read-only, those changed by S02. Story `CVN-N016-EA-S02`.

1. **Ruleset `protect-main` on `main`**: require a pull request, require linear history, block force pushes and deletions, bypass list empty. Require the status checks `qa`, `repo-hygiene` and `guardrails`, source GitHub Actions, with "require branches to be up to date before merging" on (strict mode).
2. **Merge options**: allow squash merge only; delete head branches automatically.
3. **Actions**: require actions pinned by full commit SHA; default `GITHUB_TOKEN` permissions read-only; do not allow Actions to create or approve pull requests.
4. **Security**: secret scanning and push protection, Dependabot alerts (alerts only, no version-update configuration, no automatic merges), private vulnerability reporting.
5. **Labels**: `docs`, `chore`, `trivial`, `guardrails-waiver`. Story states live in OpenProject, not in labels.
6. **CodeRabbit**: the GitHub app installed on this repository only.
7. **Variables**: `GUARDRAILS_KILL_SWITCH` absent (set to `1` only for break-glass, below).
8. **Secrets**: none, ever. No tracker key, no collector credential, no LLM key (ADR-0011). If one seems necessary, stop and write an ADR first.
9. **Collaborators**: the owner only. Labels and variables can then be set by the owner only.
10. **Issues and PRs are public**: identifiers only. If a tracker address is posted by mistake, edit the text and delete the edit history entry (the revision menu of the comment), then treat the address as disclosed.
11. **Local wiring**: `.governance.mk`, `.forbidden-strings`, `make hooks` (see `GOVERNANCE_TOOLING.md`).

## Guardrails

The job `guardrails` (`.github/workflows/pr-workflow-guardrails.yml`) runs `scripts/guardrails/check.sh` on every pull request event, including body edits. The script is the single source of the path lists: `CODE_RE` (G3, a plan dossier is required) and `SENSITIVE_RE` (G5, a committee `pr_review` is required). Its regression tests, `scripts/tests/test_guardrails.py`, run in the `repo-hygiene` job.

- **G3**: exactly one plan dossier for the PR's Story, changed by the PR or named in the body, whose header has a single `**Story**:` line naming that Story and whose single verdict line reads `PASSED` with the 8-hex committee session id. Comments and code blocks do not count.
- **G5**: exactly one body line `Committee session: <8 hex> (reviewed at <40-hex SHA>)`. *A committee review is valid only for the exact PR head commit reviewed. Any later commit, including a merge from `main`, requires a new review. Editing the PR body does not invalidate the review.* G5 checks form and freshness; that the session exists, belongs to the Story and has an accepted verdict is the owner's check (`STORY_WORKFLOW.md`).
- **Where the lines go**: the verdict line starts with `**Verdict**:` at column 0, after a blank line. The session line starts at column 0 with `Committee session:` or `**Committee session**:` (colon outside the bold), either after a `- ` list marker (no other marker is recognised) or after a blank line. The script refuses the whole text when its Markdown is ambiguous, wherever that is (for example a `<!--` quoted in inline code, a `<pre>` tag, or badly nested fences), and prints a warning: reword that passage.
- **Order of runs**: GitHub does not guarantee that concurrent runs finish in event order. Before merging, check that the last `guardrails` run is for the current body; if in doubt, make one last body edit and wait for its run.
- **Waiver**: label `guardrails-waiver` and a visible, non-empty section titled exactly `## Waiver`. The job passes with a warning and a job-summary line naming the failed guards. G6 is never waived.
- **Kill switch**: repository variable `GUARDRAILS_KILL_SWITCH=1`. No guard runs; the job passes with a warning and a job-summary line. It is never a skipped job, which GitHub would count as passed silently.

**Break-glass** (a false red blocks its own fix): set the kill switch, merge the revert PR, delete the variable, run the commands below.

## Verify the settings changed by S02

Not a full audit: the merge options, the Actions permissions and the other settings above are not read here.

Read-only; run from a clone after any settings change, and paste the output in the PR that asked for the change. `{owner}/{repo}` is filled in by `gh`.

```bash
ID=$(gh api repos/{owner}/{repo}/rulesets --jq '.[] | select(.name=="protect-main") | .id')
gh api repos/{owner}/{repo}/rulesets/$ID --jq '{target, enforcement, conditions, bypass_actors, rules: [.rules[].type]}'
gh api repos/{owner}/{repo}/rulesets/$ID --jq '.rules[] | select(.type=="required_status_checks") | .parameters'
gh api repos/{owner}/{repo}/private-vulnerability-reporting --jq .enabled
gh api repos/{owner}/{repo}/actions/variables --jq '[.variables[].name]'
gh api repos/{owner}/{repo}/collaborators --jq "[.[].login] == [\"$(gh repo view --json owner --jq .owner.login)\"]"
gh api repos/{owner}/{repo}/commits/<PR head SHA>/check-runs --jq '[.check_runs[].name] | unique'
```

Expected:

1. `target` is `branch`, `conditions.ref_name.include` is `["~DEFAULT_BRANCH"]` (the default branch is `main`) with no exclusion, `enforcement` is `active`, `bypass_actors` is `[]`, and the rules include `deletion`, `non_fast_forward`, `required_linear_history`, `pull_request` and `required_status_checks`.
2. `strict_required_status_checks_policy` is `true`, and `required_status_checks` lists exactly `qa`, `repo-hygiene` and `guardrails`, each with the GitHub Actions `integration_id`.
3. Private vulnerability reporting is `true`.
4. No `GUARDRAILS_KILL_SWITCH` among the variables.
5. `true`: the only collaborator is the owner (the comparison is local; no login is printed or posted).
6. The check-run names of a PR head include the three required contexts, spelled the same.

Before changing the ruleset, export it as the rollback baseline: `gh api repos/{owner}/{repo}/rulesets/$ID > ruleset-before.json`.
