---
description: Create a new Story end to end (OpenProject work package and GitHub issue) through the governance tooling. Use when the owner says "create story" or "new story". User-invoked; writes to OpenProject and GitHub.
argument-hint: "[cvn-id] [title]"
arguments: [cvn_id, title]
disable-model-invocation: true
allowed-tools: Read Write Bash(make obs-check) Bash(make op-create-story *) Bash(gh issue list *) Bash(gh issue view *)
---

## Goal
Create one Story with the id the owner gives, so that work starts from a tracked item (ADR-0010, ADR-0011).

## Gotchas it encodes
- The Story id and its parent Epic are assigned by the owner; never invent or increment them.
- This repository is public: the issue body contains no address, no link to the tracker, nothing private.
- `make op-create-story` is known to be defective (see the interim procedure in `documentation/process/GOVERNANCE_TOOLING.md`). Until the owner says it is fixed, stop before the dry run and hand the owner that procedure instead of running the target.

## Steps
0. `make obs-check`. If it fails, STOP and report (ADR-0013).
1. Check the id is free: `gh issue list --search "$cvn_id in:title" --state all`.
2. Draft the issue body from `documentation/templates/TEMPLATE_story.md` into a temporary file: user story, context, testable acceptance criteria as stated by the owner. Show the draft and wait for the owner's approval.
3. Dry run: `make op-create-story CVN_ID="$cvn_id" PARENT="<epic id>" TITLE="$title" BODY_FILE=<draft> DRY=1`. Show the plan and wait for approval.
4. Run it without `DRY`. Report the Story id, the `wp#<n>` and the issue number. Do not start the plan.

## Guardrails
- Never invent acceptance criteria the owner did not state or approve.
- Report identifiers only; never copy an address from the output (masked lines stay masked).
- Any failing command stops the skill with a report (ADR-0007).
