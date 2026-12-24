#!/usr/bin/env bash
# PR workflow guardrails G1–G6 (ADR-0010, ADR-0011, ADR-0012). Single source of the path lists.
#
# Called by .github/workflows/pr-workflow-guardrails.yml, and by scripts/tests/test_guardrails.py.
# Inputs (environment): BASE_SHA, HEAD_SHA (from the pull_request event), PR_TITLE, PR_BODY,
# PR_LABELS (comma-separated), KILL_SWITCH (repository variable GUARDRAILS_KILL_SWITCH).
# Runs from the repository root with full history. Uses bash and git only; no secret, no network.
#
# G1 title format · G2 Story id · G3 plan dossier with a PASSED verdict · G4 dependency
# justification · G5 committee session, reviewed at the current head, for sensitive paths ·
# G6 no tracker link. Exemptions: kill switch (all guards off) and waiver (not for G6), both
# passing with a warning and a job-summary line.
#
# Last line of output: event=guardrails result=<pass|fail|waived|disabled> failed=<G..,G..|none>

set -euo pipefail

# Paths for which G3 requires a plan dossier.
CODE_RE='^(core/|connectors/|templates/|deploy/|Dockerfile|compose.*\.ya?ml|\.github/|scripts/guardrails/|scripts/tests/test_guardrails\.py$)'
# Paths for which G5 requires a committee pr_review session.
SENSITIVE_RE='^(core/(auth|config|observability|server|http)/|deploy/|Dockerfile|compose.*\.ya?ml|\.github/|scripts/guardrails/|scripts/tests/test_guardrails\.py$)'
STORY_RE='CVN-N[0-9]+-E[A-Z]+-S[0-9]+'

: "${BASE_SHA:?BASE_SHA is required}"
: "${HEAD_SHA:?HEAD_SHA is required}"
PR_TITLE="${PR_TITLE:-}"
PR_BODY="$(printf '%s' "${PR_BODY:-}" | tr -d '\r')"
PR_LABELS="${PR_LABELS:-}"
KILL_SWITCH="${KILL_SWITCH:-}"

summary() {
  echo "$1"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then echo "$1" >>"$GITHUB_STEP_SUMMARY"; fi
}

if [ "$KILL_SWITCH" = "1" ]; then
  echo "::warning::guardrails disabled by kill switch (repository variable GUARDRAILS_KILL_SWITCH=1)"
  summary "Guardrails disabled by the kill switch: no guard ran."
  echo "event=guardrails result=disabled failed=none"
  exit 0
fi

# Drop HTML comments and fenced code blocks: markers inside them never count. The markers looked for
# start at column 0, so a fence indented by four columns or more (code, or nested in a list) cannot
# contain one and is ignored. Fails closed: where Markdown is ambiguous the whole text is refused
# (nothing is printed), so that neither a hidden marker nor a second one goes unnoticed:
# - a line inside a fenced block, less indented than its opener: it may end a list, and the block with
#   it (otherwise a block closes on a bare fence of the same character, at least as long);
# - a comment that neither starts at column 0 nor ends on its line: inline code, or a list item;
# - raw HTML that displays text as code or hides it (pre, script, style, textarea);
# - a fence or an unclosed comment glued to an HTML tag line.
# A marker line must be a list item or follow a blank line; otherwise it may sit in inline code that
# spans lines. Its value is removed: it still counts as a marker, and is malformed.
strip_md() {
  awk '
    # Fence at 0-3 columns: sets fc (character), fn (length), fi (indent), rest. Tabs are 4+ columns.
    function fence(s) {
      if (!match(s, /^ ? ? ?[`~]/)) return 0
      fi = RLENGTH - 1; s = substr(s, RLENGTH); fc = substr(s, 1, 1)
      fn = 0; while (substr(s, fn + 1, 1) == fc) fn++
      rest = substr(s, fn + 1); return fn >= 3
    }
    function open_fence() {
      if (fc == "`" && index(rest, "`")) return 0
      ochar = fc; olen = fn; oind = fi; infence = 1; return 1
    }
    dropped { next }
    { line = $0; sub(/\r$/, "", line); glued = prev; prev = (line !~ /^[ \t]*$/) }
    infence {
      match(line, /^ */)
      if (prev && RLENGTH < oind && line !~ /^\t/) dropped = 1
      else if (fence(line) && fc == ochar && fn >= olen && rest ~ /^[ \t]*$/) infence = 0
      next
    }
    !incomment { if (line ~ /^ ? ? ?<\/?[A-Za-z]/) html = 1; else if (!prev) html = 0 }
    !incomment && fence(line) && html { dropped = 1; next }
    !incomment && fence(line) && open_fence() { next }
    {
      out = ""; first = 1
      while (length(line) > 0) {
        if (incomment) {
          i = index(line, "-->"); if (i == 0) { line = ""; break }
          line = substr(line, i + 3); incomment = 0
        } else {
          i = index(line, "<!--"); if (i == 0) { out = out line; line = ""; break }
          pre = substr(line, 1, i - 1); out = out pre; line = substr(line, i + 4); incomment = 1
          if ((html || !first || pre != "") && index(line, "-->") == 0) { dropped = 1; break }
        }
        first = 0
      }
      if (tolower(out) ~ /<(pre|script|style|textarea)/) { dropped = 1; next }
      if (glued && match(out, /^(\*\*)?(Verdict|Committee session)(\*\*)?:/)) out = substr(out, 1, RLENGTH)
      text = text out "\n"
    }
    END {
      if (dropped) print "::warning::ambiguous Markdown, text refused: see Guardrails in GITHUB_SETUP.md" > "/dev/stderr"
      else printf "%s", text
    }'
}

has_label() { grep -qE "(^|,)$1(,|$)" <<<"$PR_LABELS"; }

# NUL-separated and unquoted, so that unusual file names are matched as they are. One path per line:
# a newline inside a name becomes "?".
CHANGED="$(git -c core.quotePath=false diff --name-only --no-renames -z "$BASE_SHA...$HEAD_SHA" | tr '\n\0' '?\n')"
BODY_CLEAN="$(printf '%s\n' "$PR_BODY" | strip_md)"

# The Story is named by the title and the body's **Story** field; without either, by the body.
STORY_IDS="$({ printf '%s\n' "$PR_TITLE"; printf '%s\n' "$BODY_CLEAN" | grep -E '^(- )?\*\*Story\*\*:' || true; } | grep -oE "$STORY_RE" | sort -u || true)"
[ -n "$STORY_IDS" ] || STORY_IDS="$(printf '%s\n' "$BODY_CLEAN" | grep -oE "$STORY_RE" | sort -u || true)"
STORY_ID=""
if [ "$(grep -c . <<<"$STORY_IDS" || true)" = "1" ]; then STORY_ID="$STORY_IDS"; fi

# Non-blank lines of the visible body section titled exactly "## $1".
section() {
  awk -v title="## $1" '{ t = $0; sub(/[ \t]+$/, "", t) } t == title { f = 1; next } /^## / { f = 0 } f' <<<"$BODY_CLEAN" |
    grep -vE '^[[:space:]]*$' || true
}

g1() {
  grep -qE '^(fix|feat|docs|refactor|test|chore|perf|ci|build|style)(\([^)]+\))?: .+' <<<"$PR_TITLE" && return 0
  echo "::error::G1 — title must be a conventional commit, e.g. feat(CVN-N001-EA-S02): add zotero_search_items"
  return 1
}

g2() {
  if has_label docs || has_label chore || has_label trivial; then return 0; fi
  [ -n "$STORY_ID" ] && return 0
  echo "::error::G2 — reference exactly one Story id (CVN-N<nnn>-E<x>-S<nn>) in the title or the **Story** field, or label the PR docs/chore/trivial; found: ${STORY_IDS:-none}" | tr '\n' ' '
  echo
  return 1
}

# A dossier passes when, outside comments and code blocks, its header (before the first section) has
# exactly one Story line, naming the PR's Story, and it has exactly one verdict line, which reads
# PASSED and carries the 8-hex committee session id on the same line (ADR-0012).
story_ok() {
  local lines
  lines="$(git show "$HEAD_SHA:$1" 2>/dev/null | strip_md | awk '/^## /{f=1} !f' | grep -E '^\*\*Story\*\*:' || true)"
  [ "$(grep -c . <<<"$lines" || true)" = "1" ] && grep -qE "^\*\*Story\*\*: (\`$STORY_ID\`|$STORY_ID)( |$)" <<<"$lines"
}

verdict_ok() {
  local lines
  lines="$(git show "$HEAD_SHA:$1" 2>/dev/null | strip_md | grep -E '^\*\*Verdict\*\*:' || true)"
  [ -n "$lines" ] && [ "$(printf '%s\n' "$lines" | wc -l | tr -d ' ')" = "1" ] || return 1
  grep -qE '^\*\*Verdict\*\*: (`PASSED`|PASSED)( ·|[[:space:]]*$)' <<<"$lines" || return 1
  grep -qE '\*\*Committee session\*\*: `?[0-9a-f]{8}`?( |$)' <<<"$lines"
}

g3() {
  grep -qE "$CODE_RE" <<<"$CHANGED" || return 0
  if [ -z "$STORY_ID" ]; then
    echo "::error::G3 — code or infrastructure change without exactly one Story id in the title or the **Story** field"
    return 1
  fi
  # Candidates: plan dossiers changed by the PR or named in the body, present at the head.
  local candidates mine count
  candidates="$({
    printf '%s\n' "$CHANGED" | grep -E '^documentation/reviews/[^/]+-plan\.md$' || true
    printf '%s\n' "$BODY_CLEAN" | grep -oE 'documentation/reviews/[A-Za-z0-9._-]+-plan\.md' || true
  } | sort -u | while read -r f; do
    [ -n "$f" ] && git cat-file -e "$HEAD_SHA:$f" 2>/dev/null && echo "$f"
  done || true)"
  mine="$(printf '%s\n' "$candidates" | grep -E "^documentation/reviews/[^/]*-${STORY_ID}-[^/]*-plan\.md$" || true)"
  count="$(printf '%s' "$mine" | grep -c . || true)"
  if [ "$count" != "1" ]; then
    echo "::error::G3 — expected exactly one plan dossier for $STORY_ID (in the diff or named in the body), found $count"
    return 1
  fi
  if ! story_ok "$mine"; then
    echo "::error::G3 — $mine: the header must have exactly one '**Story**:' line, naming $STORY_ID"
    return 1
  fi
  verdict_ok "$mine" && return 0
  echo "::error::G3 — $mine: the verdict line must read PASSED with the committee session id, once, after a blank line, outside comments and code blocks"
  return 1
}

g4() {
  grep -qE '^(package\.json|package-lock\.json|Dockerfile)$' <<<"$CHANGED" || return 0
  local reasons
  reasons="$(section Dependencies | grep -viE '^[[:space:]]*none[[:space:]]*$' || true)"
  [ -n "$reasons" ] && return 0
  echo "::error::G4 — package.json, lockfile or Dockerfile changed: fill the '## Dependencies' section of the PR body"
  return 1
}

# Exactly one session line; the review is valid only for the exact head commit reviewed.
g5() {
  grep -qE "$SENSITIVE_RE" <<<"$CHANGED" || return 0
  local lines line reviewed
  lines="$(printf '%s\n' "$BODY_CLEAN" | grep -E '^(- )?(\*\*)?Committee session(\*\*)?:' || true)"
  if [ -z "$lines" ] || [ "$(printf '%s\n' "$lines" | wc -l | tr -d ' ')" != "1" ]; then
    echo "::error::G5 — security-sensitive paths changed: the body needs exactly one line 'Committee session: <8 hex> (reviewed at <40-hex head SHA>)'"
    return 1
  fi
  line="$(printf '%s' "$lines" | sed -E 's/[[:space:]]+$//')"
  if ! grep -qE '^(- )?(\*\*)?Committee session(\*\*)?: `?[0-9a-f]{8}`? \(reviewed at `?[0-9a-f]{40}`?\)$' <<<"$line"; then
    echo "::error::G5 — malformed session line; expected 'Committee session: <8 lower-case hex> (reviewed at <40 lower-case hex>)', as a list item or after a blank line"
    return 1
  fi
  reviewed="$(printf '%s\n' "$line" | grep -oE '[0-9a-f]{40}')"
  if [ "$reviewed" != "$HEAD_SHA" ]; then
    echo "::error::G5 — committee review is stale (reviewed $reviewed, head $HEAD_SHA): any later commit needs a new review"
    return 1
  fi
}

g6() {
  if grep -qiE 'https?://[^ )]*(/work_packages/|/projects/[^ )]*/(roadmap|meetings|work_packages)|/api/v3/)' <<<"$PR_TITLE"$'\n'"$PR_BODY"; then
    echo "::error::G6 — the PR links to the tracker. Edit the PR: identifiers only (Story id, wp#<n>, meeting#<n>)"
    return 1
  fi
}

FAILED=""
for g in g1 g2 g3 g4 g5 g6; do
  if "$g"; then echo "G${g#g}=success"; else echo "G${g#g}=failure"; FAILED="${FAILED:+$FAILED,}G${g#g}"; fi
done

if [ -z "$FAILED" ]; then
  echo "event=guardrails result=pass failed=none"
  exit 0
fi
case ",$FAILED," in
  *,G6,*)
    echo "::error::G6 cannot be waived"
    echo "event=guardrails result=fail failed=$FAILED"
    exit 1 ;;
esac
WAIVER="$(section Waiver)"
if has_label guardrails-waiver && [ -n "$WAIVER" ]; then
  echo "::warning::guardrails waived by label and '## Waiver' section; failed guards: $FAILED"
  summary "Guardrails waived by the owner (label guardrails-waiver and '## Waiver' section). Failed guards: $FAILED."
  echo "event=guardrails result=waived failed=$FAILED"
  exit 0
fi
echo "event=guardrails result=fail failed=$FAILED"
exit 1
