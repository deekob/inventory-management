#!/usr/bin/env bash
# Stop hook: run the backend tests before Claude is allowed to finish.
# - Skips when nothing under server/ or tests/ differs from main (e.g. Plan mode turns).
# - Exit 2 on failure feeds the test output back to Claude so it keeps working.
set -uo pipefail

input="$(cat)"
# Already continuing because of this hook: don't loop forever.
if printf '%s' "$input" | grep -q '"stop_hook_active": *true'; then
  exit 0
fi

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"
cd "$root" || exit 0

changed="$( { git diff --name-only main...HEAD 2>/dev/null; git status --porcelain | cut -c4-; } \
  | grep -E '^(server|tests)/' || true)"
[ -z "$changed" ] && exit 0

if out="$(uv run --project server pytest tests -q 2>&1)"; then
  summary="$(printf '%s\n' "$out" | grep -E '[0-9]+ passed' | tail -1 | tr -d '=' | xargs)"
  printf '{"systemMessage": "Stop hook: tests green (%s)"}\n' "$summary"
  exit 0
fi

{
  echo "Stop hook: backend tests are failing. Fix them before finishing."
  printf '%s\n' "$out" | tail -40
} >&2
exit 2
