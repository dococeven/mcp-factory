---
name: story-advance
description: Moves an mcp-factory Story to its next state of STORY_WORKFLOW.md through the governance tooling, after checking the entry criteria. User-invoked only, as /story-advance <STORY-ID> <target state>.
disable-model-invocation: true
---

# story-advance

Follows `documentation/process/SKILL_AUTHORING_STANDARD.md`. States and criteria: `documentation/process/STORY_WORKFLOW.md` (main path `New`, `In specification`, `Specified`, `In progress`, `Developed`, `In testing`, `Tested`, `Closed`; escapes `On hold` and `Rejected`, set only on the owner's instruction).

## Steps

1. Run `make obs-check`. If it fails, stop and report.
2. Read the Story's current state through the governance tooling. The target must be a transition allowed by `STORY_WORKFLOW.md`; otherwise stop.
3. Check the target's entry criteria and gather the evidence:
   - `In specification`: the branch exists and `make obs-check` passed.
   - `Specified`: the plan's verdict block shows `PASSED`, or `REJECTED` with a complete owner waiver; the session is logged as a meeting.
   - `In progress`: no other Story is in `In progress`; the branch exists.
   - `Developed`: the PR exists with its conventional title and the Story id; `make qa` green.
   - `In testing`: the PR is squash-merged by the owner (`gh pr view --json state,mergedAt`) and CI is green on `main`.
   - `Tested`: deployed per the runbook; `server_started` with the build SHA seen in Grafana; post-deploy smoke passed (ADR-0013).
   - `Closed`: the GitHub issue is closed with a validation comment.
   - Documentation-only and chore Stories go from `Developed` to `Closed` at merge.
4. If a criterion fails, stop and say which.
5. Change the state with `make story-state ARGS="..."` (commands from `.governance.mk`), with the verdict or evidence as identifiers (session id, `meeting#<n>`, PR number, commit SHA). If the tooling is not wired (`event=gov_refused`), ask the owner to change it.
6. Update the `State` line of `documentation/stories/<STORY-ID>.md` on the Story's branch while it is open, and report the new state.

Never merge, push to `main`, close a version or write a waiver to make a criterion pass.
