#!/usr/bin/env bash
set -euo pipefail

session_dir="${XDG_DATA_HOME:-$HOME/.local/share}/kitty-sessions"
list="find '$session_dir' -maxdepth 1 -name '*.kitty-session' -printf '%f\n' | sed 's/\.kitty-session\$//' | sort"

selection=$(bash -c "$list" | fzf --reverse --prompt 'session > ' \
    --header 'ctrl-d: delete session' \
    --bind "ctrl-d:execute-silent(kitten @ action close_session \"{}\"; rm -f '$session_dir'/{}.kitty-session)+reload($list)") || exit 0

kitten @ action goto_session "$(printf "%q" "$session_dir/$selection.kitty-session")"
