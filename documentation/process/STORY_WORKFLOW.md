# Story workflow

Applies ADR-0010 and ADR-0011. A Story is the unit of work; an Epic groups Stories; a version (sprint) in OpenProject schedules them. OpenProject is the source of truth for Stories and their state.

## Identifiers

- Need: `CVN-N<nnn>` · Epic: `CVN-N<nnn>-E<letters>` · Story: `CVN-N<nnn>-E<letters>-S<nn>`
- Each Story is a work package (`wp#<n>`) with one GitHub issue in this repository whose title starts with the Story id.
- Epic and Story documents, when needed, go under `documentation/epics/` and `documentation/stories/<story id>/`.

## States

Eight happy-path states and two escapes. The state is carried by the work package in OpenProject and changed only with `make op-transition` (skill `story-advance`), which records a verdict and evidence.

| # | State | Entered when | Gate to leave | Artefact |
|---|---|---|---|---|
| 1 | `New` | Story created in the active version, issue opened | Owner picks it | Work package + issue |
| 2 | `In specification` | Plan dossier being written | Dossier complete | `documentation/reviews/<date>-<story>-<slug>-plan.md` |
| 3 | `Specified` | Plan review verdict `PASSED` | Implementation starts (single WIP) | Verdict block in the dossier, session logged as a meeting |
| 4 | `In progress` | Branch created | `make qa` green, docs updated | Branch + commits |
| 5 | `Developed` | PR opened | CodeRabbit findings addressed, committee `pr_review` on sensitive paths, CI green | PR |
| 6 | `In testing` | PR squash-merged by the owner | Deployed per runbook, post-deploy smoke done | Merge commit, smoke notes |
| 7 | `Tested` | Smoke passed | Owner validates | Validation comment on the issue |
| 8 | `Closed` | Issue closed | n/a | Closing comment on the work package: PR number, commit SHA, verdict |

Escapes: `On hold` (blocked; reason and unblock condition recorded) and `Rejected` (will not be done; reason recorded).

## Rules

- One Story `In progress` at a time. Several may wait in `Specified`.
- A `REJECTED` plan review sends the Story back to `In specification`.
- Documentation-only and chore changes may skip states 2–3; they still go through a PR.
- Stories with no deployable change (docs, CI) go from `Developed` to `Closed` at merge.
- Pulling a Story from the `Backlog` version needs a written justification on the work package.
- Hot-fixes follow the same flow, as a Story marked `[hotfix]` in the open version.
- When the last Story of a version closes, the owner checks the version's gate, writes its closure note and closes it deliberately; it is never closed as a side effect.

## Plan review

The dossier is reviewed by the expert committee (ADR-0012): `make committee TYPE=plan_review ARTIFACT=<dossier> QUESTION="<explicit decisions to validate>" ISSUE="#<n>"`, then `make committee-meeting SESSION=<session file> WP=<n>`. The skill `committee-review` runs both and fills the verdict block. The question must list the decisions to validate; a vague question gives a vague verdict. A session costing more than 2 USD is flagged: tighten the dossier rather than re-running the full panel.

Wiring, secrets and what may be written in this repository: `documentation/process/GOVERNANCE_TOOLING.md`.
