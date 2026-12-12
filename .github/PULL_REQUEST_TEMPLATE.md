## Summary

<!-- 1–3 sentences. What changes and why. -->

## Linked work

<!-- Identifiers only. Never a link to the tracker (ADR-0011). -->

- **Story**: `CVN-N<nnn>-E<x>-S<nn>` · `wp#<n>`
- **Plan dossier**: `documentation/reviews/<file>-plan.md` (verdict: PASSED on YYYY-MM-DD)
- **Committee session**: `<8 hex>` (pr_review, required for auth, config, observability, Dockerfile, compose, workflows; otherwise "n/a")
- **ADRs touched**: `ADR-<NNNN>` (new or modified, otherwise "none")
- **Closes**: #<issue>

## Changes

-

## Dependencies

<!-- Required if package.json or the lockfile changes: package, exact version, why, what was checked. Otherwise write "none". -->

none

## Test plan

- [ ] `make qa` passes locally
- [ ] New or updated tests: `<paths>`
- [ ] No test calls the real Zotero API
- [ ] Documentation updated (`CLAUDE.md`, design doc, runbook, `CHANGELOG.md` as relevant)
- [ ] No ADR invariant violated
- [ ] No secret, hostname or personal identifier in the diff (ADR-0009), no tracker address anywhere (ADR-0011)
- [ ] Events added or changed are documented in `observability/README.md` and on the dashboard (ADR-0013)

## Risk and rollback

- **Risk**:
- **Rollback**:
