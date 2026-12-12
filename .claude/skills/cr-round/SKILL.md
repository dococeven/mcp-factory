---
description: Run a CodeRabbit review round to completion on a PR. Use when a PR has a CodeRabbit (coderabbitai) review to address, or the owner says "cr round". Classifies findings, fixes the valid ones, replies, re-requests, waits for CI and never merges. User-invoked.
argument-hint: "[pr-number]"
arguments: [pr]
disable-model-invocation: true
allowed-tools: Read Edit Bash(git add *) Bash(git commit *) Bash(git push) Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git revert *) Bash(gh pr view *) Bash(gh pr comment *) Bash(gh pr checks *) Bash(gh pr diff *) Bash(make lint) Bash(make typecheck) Bash(make test-unit) Bash(make obs-check)
---

## Goal
Take one CodeRabbit review round on a PR from "review posted" to "fixed, replied, CI green, re-requested", without ever merging.

## Gotchas it encodes
- **CI flags, not local defaults**: always verify with `make lint`, `make typecheck`, `make test-unit`, which are what CI runs.
- **Never merge**: merging is the owner's step. The tool grant excludes `gh pr merge` and all destructive git.

## Steps
0. `make obs-check`. If it fails, STOP and report (ADR-0013).
1. Resolve the PR: `${pr:-the PR for the current branch}`. Fetch the latest review: `gh pr view $pr --json reviews,comments`, take the most recent `coderabbitai` review. If the command fails, STOP and report.
2. For each finding, verify it against the CURRENT code (reviews can flag stale lines). Classify: Major/Minor and still valid → fix; Trivial, wrong or stale → decline with a one-line reason.
3. Apply fixes with `Edit`, matching the surrounding style. A finding that would require a new dependency or would touch an ADR invariant is not fixed in-round: report it to the owner.
4. Run `make lint`, `make typecheck`, `make test-unit`. Fix until clean. If a check cannot pass, STOP and report; never push red.
5. Commit and push: `git commit -m "fix(<cvn_id>): address CodeRabbit r<N> (<n> findings)"`, then `git push`. No co-author trailer.
6. Reply on the PR with each finding's disposition (fixed and how, or declined and why), then re-request: `gh pr comment $pr --body "@coderabbitai review"`.
7. Wait for CI and the new review. If findings come back, loop from step 1.
8. STOP. Report mergeability and the round outcome to the owner.

## Guardrails
- At most 3 rounds per PR in one sitting; after that, or if CI has not settled after about 10 minutes, stop and hand over.
- Any failing `gh`, `git`, lint or test command stops the round with a clear report (ADR-0007).
- Rollback: `git revert <sha>`, never `reset` or force-push.
- Never paste secrets, hostnames, tracker links or log lines containing them into PR comments (ADR-0009, ADR-0011).
