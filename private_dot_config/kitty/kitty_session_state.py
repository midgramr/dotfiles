import json
import os
import re

from kittens.tui.handler import result_handler


def main(args):
    pass


def sessions_dir():
    data_home = os.environ.get("XDG_DATA_HOME")
    base = data_home if data_home else os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "kitty-sessions")


def loaded_sessions(boss):
    from kitty.fast_data_types import get_options
    from kitty.session import get_all_known_sessions

    known = get_all_known_sessions()
    startup = os.path.realpath(getattr(get_options(), "startup_session", None) or "")
    base = sessions_dir()
    sessions = []
    for name in sorted(boss.all_loaded_session_names):
        path = known.get(name, "")
        if not path:
            candidate = os.path.join(base, f"{name}.kitty-session")
            path = candidate if os.path.exists(candidate) else ""
        sessions.append({"name": name, "path": path, "startup": os.path.realpath(path) == startup})
    return sessions


def save_sessions(boss, flags=()):
    from kitty.config import atomic_save
    from kitty.session import default_save_as_session_opts

    saved = []
    for entry in loaded_sessions(boss):
        path = entry["path"]
        # The startup session is regenerated from the template, never overwrite it.
        # Also never resurrect a session file that no longer exists.
        if not path or entry["startup"] or not os.path.exists(path):
            continue
        opts = default_save_as_session_opts()
        opts.save_only = True
        opts.use_foreground_process = "--use-foreground-process" in flags
        opts.match = f"session:^{re.escape(entry['name'])}$"
        text = "\n".join(boss.serialize_state_as_session(path, opts))
        if not text:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        atomic_save(text.encode(), path)
        saved.append(path)
    return saved


@result_handler(no_ui=True)
def handle_result(args, result, target_window_id, boss):
    mode = args[1] if len(args) > 1 else "list"
    if mode == "save":
        return json.dumps({"saved": save_sessions(boss, args[2:])})
    return json.dumps(loaded_sessions(boss))
