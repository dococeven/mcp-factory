<!--
Template for an Architecture Decision Record. Copy to documentation/adr/<NNNN>-<kebab-slug>.md
where <NNNN> is the next zero-padded ADR number. See documentation/adr/index.md for the index
and next-number convention.
-->

# ADR-<NNNN> — <TITLE>

**Status**: `draft | active | superseded by ADR-XXXX | deprecated`
**Date**: YYYY-MM-DD
**Introduced by**: `CVN-N<nnn>-E<letters>-S<nn>` / PR #<n>
**Supersedes**: `ADR-XXXX` (if applicable)

---

## Context

<What is the forcing function? What observations, incidents, or constraints make this decision necessary? Link to data / issues. 2-4 paragraphs.>

## Decision

<What is being decided, precisely. Use concrete names (env vars, file paths, API shapes). The decision is binary / enumerated — not "we should consider".>

## Invariants

<The rules this ADR imposes that MUST hold forever (or until superseded). Each invariant is verifiable by reading code or config.>

- **Invariant 1**: <testable rule>
- **Invariant 2**: ...

## Alternatives rejected

<Minimum 2 alternatives, with a one-line rationale each. Evidence the decision was considered, not defaulted.>

- **<Alternative name>**: <why not>
- **<Alternative name>**: <why not>

## Consequences

<What downstream effects does this decision force? What costs, what's now easier/harder?>

- **Positive**: ...
- **Negative**: ...
- **Neutral**: ...

## Rollback

<How to undo this decision if proven wrong. Link the rollback commit pattern or config flip if applicable.>

## References

- Story: `<story_id>`
- Related ADRs: `<list>`
- PRs: `#<n>`
- External: <links if any>
