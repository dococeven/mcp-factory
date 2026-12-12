#!/usr/bin/env bash
# Pre-commit hook: refuse staged files that contain a string listed in the git-ignored
# .forbidden-strings (tracker host, tailnet name, NAS host, Zotero user id...). ADR-0009, ADR-0011.
# Does nothing when the list is absent (contributors without access to private infrastructure).
set -uo pipefail
LIST=".forbidden-strings"
[ -f "$LIST" ] || exit 0
PATTERNS="$(mktemp)"; trap 'rm -f "$PATTERNS"' EXIT
grep -vE '^\s*(#|$)' "$LIST" > "$PATTERNS" || true
[ -s "$PATTERNS" ] || exit 0
STATUS=0
for f in "$@"; do
  [ -f "$f" ] || continue
  if grep -qiFf "$PATTERNS" -- "$f"; then
    echo "forbidden string found in: $f (line numbers: $(grep -niFf "$PATTERNS" -- "$f" | cut -d: -f1 | tr '\n' ' '))"
    STATUS=1
  fi
done
[ "$STATUS" = 0 ] || echo "Commit refused (ADR-0009 / ADR-0011). Remove the string; do not paste it elsewhere."
exit "$STATUS"
