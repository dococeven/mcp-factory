# PR review — `<STORY-ID>` — PR #<n> — <title>

**Story**: `<STORY-ID>` · **PR**: #<n> · **Plan**: `documentation/reviews/<plan file>.md` · **Date**: YYYY-MM-DD · **Revision**: <n> · **Size**: <lines> lines, ~<tokens> tokens
**Reviewed base**: `<40 hex>` · **Reviewed content**: commit `<40 hex>` or tree `<40 hex>`. The next commit adds this dossier with no other change (the PR head commit, not the synthetic merge commit)

> Self-contained and public (ADR-0012): it is sent to the committee's model providers, so it contains no secret, host name or tracker address (ADR-0009, ADR-0011). After the review, only the verdict block may change; any other change, a new commit, a merge from the base branch or a rebase needs a new review.

**Previous reviews** (revision 2 and later): <sessions and verdicts, previous dossier digest and reviewed head; each earlier finding and its treatment>

## 1. What changed

<summary of the diff, by area; why>

| File | +/− | Risk | Evidence |
|---|---|---|---|
| `<path>` | +a/−b | critical / control / low | <excerpt id, test ids or one-line reason; flag a removed control, assertion or validation> |

**Maintenance delta**: `production +a/−b | tests +c/−d | docs +e/−f | files +g/−h | dependencies +i/−j`

## 2. Sensitive paths touched

<the `sensitive` paths of `.github/guardrails/policy.toml` that this PR changes, and the controls each one carries>

## 3. Conformance to the plan

| Plan item | Where in the diff | Status |
|---|---|---|
| <item> | `<path>` | done / departed (see §5) |

## 4. Tests and evidence

- CI: `guardrails`, `repo-hygiene`, `qa` — <results, run links>
- Negative and positive controls: <results>
- Carried obligations met: <list>

No test calls the real model API or needs a real key.

## 5. Departures from the plan

<none, or each departure with its reason>

## 6. Critical excerpts

**E1** — `<path>`, lines <a–b>:

```diff
<excerpt; no secret, host or private string>
```

Full diff: `git diff <base> <reviewed content>`, SHA-256 of its output `<64 hex>`. This dossier is not in it: the next commit adds it.

## 7. Question for the committee

<the explicit list of decisions to validate>

---

## Verdict

**Verdict**: `PASSED | REJECTED | INCONCLUSIVE` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**:

**Waiver**:
