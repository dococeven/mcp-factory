#!/bin/bash
# save-plan.sh — fired after ExitPlanMode.
# Archives the plan written during plan mode under documentation/reviews/, named after the
# Story id found in the current branch. Never fails the session.

INPUT=$(cat)
TRANSCRIPT=$(echo "$INPUT" | jq -r '.transcript_path // empty')
CWD=$(echo "$INPUT" | jq -r '.cwd // empty')
if [ -z "$TRANSCRIPT" ] || [ -z "$CWD" ] || [ ! -f "$TRANSCRIPT" ]; then exit 0; fi

STORY=$(cd "$CWD" && git branch --show-current 2>/dev/null | grep -oE 'CVN-N[0-9]+(-E[A-Z]+)?-S[0-9]+')
if [ -z "$STORY" ]; then exit 0; fi

PLAN_PATH=$(grep '"file_path"' "$TRANSCRIPT" | grep -oE '"file_path"\s*:\s*"[^"]+\.md"' | tail -1 | sed 's/.*"file_path"\s*:\s*"//;s/"$//')
if [ -z "$PLAN_PATH" ] || [ ! -f "$PLAN_PATH" ]; then exit 0; fi
case "$PLAN_PATH" in "$CWD"/documentation/reviews/*) exit 0 ;; esac

TARGET_DIR="$CWD/documentation/reviews"
mkdir -p "$TARGET_DIR"
TARGET="$TARGET_DIR/$(date +%Y-%m-%d)-$STORY-plan-mode.md"
if [ -f "$TARGET" ]; then TARGET="${TARGET%.md}-$(date +%H%M%S).md"; fi
cp "$PLAN_PATH" "$TARGET"
echo "Plan saved to ${TARGET#$CWD/}"
exit 0
