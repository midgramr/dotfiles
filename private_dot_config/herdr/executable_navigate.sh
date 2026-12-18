#!/usr/bin/env bash
# Usage: navigate.sh <left|down|up|right>
# In a Vim pane, forward alt+hjkl so smart-splits.nvim handles it; otherwise move herdr focus,
# falling back to forwarding the key when there is no pane in that direction.

set -euo pipefail

dir="$1"
herdr="${HERDR_BIN_PATH:-herdr}"
pane="${HERDR_PANE_ID:-${HERDR_ACTIVE_PANE_ID:-}}"

case "$dir" in
  left) key="alt+h" ;;
  down) key="alt+j" ;;
  up) key="alt+k" ;;
  right) key="alt+l" ;;
  *) echo "usage: navigate.sh <left|down|up|right>" >&2; exit 2 ;;
esac

[ -n "$pane" ] || exit 0

send_key() {
  exec "$herdr" pane send-keys "$pane" "$key"
}

if "$herdr" pane process-info --pane "$pane" 2>/dev/null |
  jq -e '[.result.process_info.foreground_processes[]? | (.name // "") | ascii_downcase
    | select(test("^g?(view|l?n?vim?x?)(diff)?$"))] | length > 0' >/dev/null 2>&1; then
  send_key
fi

out="$("$herdr" pane focus --direction "$dir" --pane "$pane" 2>/dev/null)" || send_key
[ "$(jq -r '.result.focus.changed // false' <<<"$out" 2>/dev/null)" = "true" ] || send_key
