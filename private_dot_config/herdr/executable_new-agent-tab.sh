#!/usr/bin/env bash

set -euo pipefail

h="${HERDR_BIN_PATH:-herdr}"
ws="${HERDR_WORKSPACE_ID:-$HERDR_ACTIVE_WORKSPACE_ID}"
n=$("$h" tab list --workspace "$ws" | jq '[.result.tabs[].label | select(test("^[0-9]+$")) | tonumber] | (max // 1) + 1')
p=$("$h" tab create --workspace "$ws" --label "$n" --focus | jq -r .result.root_pane.pane_id)
"$h" agent start "$ws-agent-$n" --kind claude --pane "$p"
