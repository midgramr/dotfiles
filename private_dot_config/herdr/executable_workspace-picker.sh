#!/usr/bin/env bash

set -euo pipefail

h="${HERDR_BIN_PATH:-herdr}"
id=$("$h" workspace list | jq -r '.result.workspaces[] | "\(.workspace_id)\t\(.label)"' | fzf --with-nth=2 --delimiter='\t' | cut -f1)
[ -n "$id" ] && "$h" workspace focus "$id" >/dev/null
