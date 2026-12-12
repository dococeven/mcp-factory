---
description: Submit a plan dossier or a pull request to the expert committee, log the session as a meeting, and record the verdict in the repository. Use when the owner says "committee review", "plan review" or "pr review". User-invoked; calls external LLM providers and writes to OpenProject.
argument-hint: "[plan_review|pr_review] [dossier-path] [wp]"
arguments: [type, artifact, wp]
disable-model-invocation: true
allowed-tools: Read Edit Bash(make obs-check) Bash(make committee *) Bash(make committee-meeting *) Bash(gh pr view *) Bash(gh pr diff *) Bash(git diff *)
---

## Goal
Get a committee verdict on a self-contained dossier and leave the audit trail required by ADR-0012.

## Gotchas it encodes
- The committee has no access to the repository: the dossier must be readable alone. For `pr_review`, write a dossier under `documentation/reviews/` containing the summary, the relevant diff and the ADR check.
- The dossier leaves the machine: it is sent to LLM providers. It must contain nothing private.
- Session records are private: only verdict, session id, meeting number and blockers are written here.

## Steps
0. `make obs-check`. If it fails, STOP and report.
1. Read the dossier. Refuse to submit if it contains a secret, an address or personal data, or if it is not self-contained; say what to fix.
2. Draft the `QUESTION`: the explicit list of decisions to validate. Show it to the owner and wait for approval (this step spends money).
3. `make committee TYPE=$type ARTIFACT=$artifact QUESTION="..." ISSUE="#<n>"`. Note the session id and the session path printed after `<governance>/`.
4. `make committee-meeting SESSION=<that relative path> WP=$wp`. Note the meeting number.
5. Fill the verdict block of the dossier (plan review) or add `Committee session: <id>` to the PR description text for the owner to paste (PR review): verdict, date, session id, `meeting#<n>`, blockers in your own words.
6. Report verdict and blockers. On `REJECTED`, STOP: the owner addresses the blockers or writes a waiver.

## Guardrails
- One session per invocation. A cost above 2 USD is reported; do not re-run the full panel, tighten the dossier.
- Never copy session content beyond the verdict fields. Never open files in the governance checkout.
- Any failing command stops the skill.
