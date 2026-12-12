---
description: Advance an OpenProject Story to its next workflow state after verifying that the gate is really met, deriving verdict and evidence from the session, and getting the owner's approval. Use when the owner says "advance the story", "move <cvn-id> to <state>" or "close the story". User-invoked; writes to OpenProject.
argument-hint: "[wp] [--to STATE]"
arguments: [wp, to]
disable-model-invocation: true
allowed-tools: Read Bash(make obs-check) Bash(make op-transition *) Bash(make op-transition-dry *) Bash(git status *) Bash(git branch *) Bash(git log *) Bash(gh pr view *) Bash(gh pr checks *) Bash(gh run list *) Bash(gh issue view *)
---

## Goal
Move ONE Story to its next state, only after checking the gate of `documentation/process/STORY_WORKFLOW.md`.

## Gates to verify before proposing a transition
| To | Evidence required |
|---|---|
| `Specified` | Plan dossier with verdict `PASSED` (or owner waiver), session id, meeting number |
| `In progress` | No other Story in progress; branch created |
| `Developed` | PR open, `make qa` green |
| `In testing` | PR squash-merged by the owner, CI green on `main` |
| `Tested` | Deployed per runbook; `server_started` with the build SHA seen in Grafana; smoke passed (ADR-0013) |
| `Closed` | GitHub issue closed with validation comment |

## Steps
0. `make obs-check`. If it fails, STOP and report.
1. Collect the evidence with read-only commands. If a gate is not met, STOP and say what is missing; never transition on intent.
2. Compose `VERDICT` (one line) and `EVIDENCE` (PR number, commit SHA, session id, `meeting#<n>`; identifiers only).
3. `make op-transition-dry WP=$wp TO="<state>" VERDICT="..." EVIDENCE="..."`. Show the plan and wait for the owner's explicit approval.
4. `make op-transition ...` with the same values. Report the result.

## Guardrails
- One transition per invocation; no state skipping. A non-canonical edge is the owner's to force by hand.
- Evidence contains no address. Any failing command stops the skill.
- Closing a version is never done by this skill.
