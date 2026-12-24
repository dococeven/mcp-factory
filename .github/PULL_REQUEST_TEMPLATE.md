## Summary

<!-- 1–3 sentences. What changes and why. -->

## Linked work

<!-- Identifiers only. Never a link to the tracker (ADR-0011). -->

- **Story**: `CVN-N<nnn>-E<x>-S<nn>` · `wp#<n>`
- **Plan dossier**: `documentation/reviews/<file>-plan.md` (verdict: PASSED on YYYY-MM-DD)
- **Committee session**: `<8 hex>` (reviewed at `<40-hex head SHA>`)

  <!-- pr_review, required for the sensitive paths of scripts/guardrails/check.sh; otherwise write "n/a". Keep nothing after the parenthesis (G5). Valid only for that exact head: any later commit, including a merge from main, needs a new review; a body edit does not. -->

- **ADRs touched**: `ADR-<NNNN>` (new or modified, otherwise "none")
- **Closes**: #<issue>

## Changes

-

## Dependencies

<!-- Required if pyproject.toml, uv.lock or the Dockerfile changes: package, exact version, why, what was checked. Otherwise write "none". -->

none

## Test plan

- [ ] `make qa` passes locally
- [ ] New or updated tests: `<paths>`
- [ ] No test calls the real Zotero API
- [ ] Documentation updated (`CLAUDE.md`, design doc, runbook, `CHANGELOG.md` as relevant)
- [ ] No ADR invariant violated
- [ ] No secret, hostname or personal identifier in the diff (ADR-0009), no tracker address anywhere (ADR-0011)
- [ ] Events added or changed are documented in `observability/README.md` and on the dashboard (ADR-0013)
- [ ] Sensitive PR: before merging, the owner verifies that the referenced committee session exists, belongs to the same Story, has an accepted verdict and was given at the current head, and posts the owner-check comment (`STORY_WORKFLOW.md`)

## Risk and rollback

- **Risk**:
- **Rollback**:
