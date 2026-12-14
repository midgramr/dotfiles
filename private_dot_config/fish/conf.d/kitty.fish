if status is-interactive; and set -q KITTY_WINDOW_ID
    type -q kitty-ensure-default-session.py; and kitty-ensure-default-session.py >/dev/null 2>&1
end
