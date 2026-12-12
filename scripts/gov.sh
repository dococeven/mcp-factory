#!/usr/bin/env bash
# gov.sh — run one script of the private governance checkout (ADR-0011, ADR-0012).
# Usage: scripts/gov.sh <script-name.py> [args...]
# - location comes from GOVERNANCE_HOME / GOVERNANCE_PYTHON (set in the git-ignored .governance.mk)
# - output lines containing a string listed in .forbidden-strings are masked;
#   the governance checkout path is shown as <governance>
# - the exit code of the governance script is preserved
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${GOVERNANCE_HOME:?GOVERNANCE_HOME is not set: create .governance.mk (see documentation/process/GOVERNANCE_TOOLING.md)}"
: "${GOVERNANCE_PYTHON:?GOVERNANCE_PYTHON is not set: create .governance.mk (see documentation/process/GOVERNANCE_TOOLING.md)}"
SCRIPT="${1:?usage: gov.sh <script-name.py> [args...]}"; shift
case "$SCRIPT" in */*|*..*) echo "event=gov_refused reason=script_name_must_be_a_bare_file_name" >&2; exit 2 ;; esac
TARGET="$GOVERNANCE_HOME/scripts/$SCRIPT"
[ -f "$TARGET" ] || { echo "event=gov_refused reason=script_not_found script=$SCRIPT" >&2; exit 2; }

PATTERNS="$(mktemp)"; trap 'rm -f "$PATTERNS"' EXIT
{ [ -f "$ROOT/.forbidden-strings" ] && grep -vE '^\s*(#|$)' "$ROOT/.forbidden-strings"; true; } > "$PATTERNS"

"$GOVERNANCE_PYTHON" "$TARGET" "$@" 2>&1 | awk -v pf="$PATTERNS" -v home="$GOVERNANCE_HOME" '
  BEGIN { while ((getline p < pf) > 0) if (length(p)) pat[++n] = tolower(p) }
  { while ((k = index($0, home)) > 0) $0 = substr($0, 1, k - 1) "<governance>" substr($0, k + length(home)); l = tolower($0); for (i = 1; i <= n; i++) if (index(l, pat[i])) { print "[line masked: contained a forbidden string]"; next } print }'
exit "${PIPESTATUS[0]}"
