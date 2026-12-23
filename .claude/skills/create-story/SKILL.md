---
name: create-story
description: Creates an mcp-factory Story in the tracker through the governance tooling, its GitHub issue, and its Story file. User-invoked only, as /create-story <epic> <title>.
disable-model-invocation: true
---

# create-story

Follows `documentation/process/SKILL_AUTHORING_STANDARD.md` and `documentation/process/STORY_WORKFLOW.md`. Identifiers only; never print a tracker address.

## Steps

1. Run `make obs-check`. If it fails, stop and report.
2. Check the inputs: an existing Epic (for example `CVN-N016-EA`) and a title. Ask for nothing else; never invent an id.
3. Create the Story under its Epic in tracker project `mcp-factory` with `make story-create ARGS="..."` (commands from `.governance.mk`). If the capability refuses (`event=gov_refused`), stop and ask the owner for the Story id and `wp#` (manual fallback in `GOVERNANCE_TOOLING.md`).
4. Open the GitHub issue unless one already carries the Story id (`gh issue list --search "<STORY-ID> in:title" --state all`): title `[Story] <STORY-ID> — <title>`, body with the goal and the acceptance criteria, no tracker link (`gh issue create`).
5. Write `documentation/stories/<STORY-ID>.md` from `documentation/templates/TEMPLATE_story.md`, state `New`, with the Story id, `wp#` and issue number.
6. Report the Story id, `wp#<n>` and issue number. The Story file is committed on that Story's branch, not on `main`.
