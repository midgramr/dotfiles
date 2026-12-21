#!/usr/bin/env bash
# Usage: navigate.sh <left|down|up|right>
# In a Vim pane, forward alt+hjkl so smart-splits.nvim handles it; otherwise move herdr focus,
# falling back to forwarding the key when there is no pane in that direction.
# Talks to the herdr socket directly (one `nc` per request, no jq); falls back to the herdr CLI.

set -euo pipefail
shopt -s nocasematch

dir="$1"
herdr="${HERDR_BIN_PATH:-herdr}"
socket="${HERDR_SOCKET_PATH:-}"
pane="${HERDR_PANE_ID:-${HERDR_ACTIVE_PANE_ID:-}}"

case "$dir" in
  left) key="alt+h" ;;
  down) key="alt+j" ;;
  up) key="alt+k" ;;
  right) key="alt+l" ;;
  *) echo "usage: navigate.sh <left|down|up|right>" >&2; exit 2 ;;
esac

[ -n "$pane" ] || exit 0

# request <method> <params-json> <cli args...>
request() {
  local method="$1" params="$2" out=""
  shift 2
  if [ -n "$socket" ] && [ -S "$socket" ] && command -v nc >/dev/null 2>&1; then
    out=$(printf '{"id":"nav","method":"%s","params":%s}\n' "$method" "$params" |
      nc -U "$socket" 2>/dev/null) || true
  fi
  if [ -z "$out" ]; then
    out=$("$herdr" "$@" 2>/dev/null) || true
  fi
  printf '%s' "$out"
}

send_key() {
  request pane.send_keys "{\"pane_id\":\"$pane\",\"keys\":[\"$key\"]}" \
    pane send-keys "$pane" "$key" >/dev/null
  exit 0
}

is_vim() {
  local rest="$1" name match
  while [[ $rest =~ \"name\":\"([^\"]*)\" ]]; do
    name="${BASH_REMATCH[1]}"
    match="${BASH_REMATCH[0]}"
    [[ $name =~ ^g?(view|l?n?vim?x?)(diff)?$ ]] && return 0
    rest="${rest#*"$match"}"
  done
  return 1
}

info="$(request pane.process_info "{\"pane_id\":\"$pane\"}" pane process-info --pane "$pane")"
if is_vim "$info"; then
  send_key
fi

out="$(request pane.focus_direction "{\"pane_id\":\"$pane\",\"direction\":\"$dir\"}" \
  pane focus --direction "$dir" --pane "$pane")"
[[ $out =~ \"changed\"[[:space:]]*:[[:space:]]*true ]] || send_key
