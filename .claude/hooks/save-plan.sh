#!/bin/bash
# save-plan.sh — PostToolUse hook on ExitPlanMode.
# Archives the approved plan under documentation/reviews/ of the repository, named after the
# Story id found in the current branch. Never fails the session: every early exit is 0.
#
# Input: the hook's JSON on stdin. For ExitPlanMode, tool_response carries the approved plan
# (`plan`) and the plan file path (`filePath`); tool_input carries `plan` and `planFilePath`.
# The plan is taken from those fields, never by searching the transcript, which may lag.
# Output: a JSON `systemMessage`, shown to the user; plain stdout of a PostToolUse hook is not.

INPUT=$(cat)
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty' 2>/dev/null)
[ -n "$CWD" ] && [ -d "$CWD" ] || exit 0

ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) || exit 0
BRANCH=$(git -C "$ROOT" branch --show-current 2>/dev/null)
# Branch names are lowercase (feat/cvn-n016-ea-s04-slug); the Story id is written in uppercase.
STORY=$(printf '%s' "$BRANCH" | grep -oiE 'cvn-n[0-9]+(-e[a-z]+)?-s[0-9]+' | head -1 | tr '[:lower:]' '[:upper:]')
[ -n "$STORY" ] || exit 0

PLAN_FILE=$(printf '%s' "$INPUT" | jq -r '.tool_response.filePath // .tool_input.planFilePath // empty' 2>/dev/null)
PLAN_TEXT=$(printf '%s' "$INPUT" | jq -r '.tool_response.plan // .tool_input.plan // empty' 2>/dev/null)

# A plan already written under documentation/reviews/ is not copied again.
case "$PLAN_FILE" in "$ROOT"/documentation/reviews/*) exit 0 ;; esac

TARGET_DIR="$ROOT/documentation/reviews"
BASE="$TARGET_DIR/$(date +%Y-%m-%d)-$STORY-plan-mode"
TARGET="$BASE.md"
N=2
# Never overwrite an earlier plan of the same day.
while [ -e "$TARGET" ]; do TARGET="$BASE-$N.md"; N=$((N + 1)); done

mkdir -p "$TARGET_DIR" || exit 0
if [ -n "$PLAN_FILE" ] && [ -f "$PLAN_FILE" ]; then
  cp "$PLAN_FILE" "$TARGET" || exit 0
elif [ -n "$PLAN_TEXT" ]; then
  printf '%s\n' "$PLAN_TEXT" > "$TARGET" || exit 0
else
  exit 0
fi

jq -n --arg m "Plan saved to ${TARGET#"$ROOT"/}" '{systemMessage: $m}'
exit 0
