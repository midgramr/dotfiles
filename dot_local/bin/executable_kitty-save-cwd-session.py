#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from pathlib import Path


def config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "kitty"


def sessions_dir() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base / "kitty-sessions"


def main() -> int:
    cwd = os.getcwd()
    name = os.path.basename(cwd) or "root"
    session_file = sessions_dir() / f"{name}.kitty-session"

    if session_file.exists():
        return 0

    template_file = config_dir() / "default.kitty-session"
    try:
        template = template_file.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"kitty-save-cwd-session: failed to read template '{template_file}' ({exc})", file=sys.stderr)
        return 1

    data = template.replace("@@session@@", name).replace("@@session-path@@", cwd)
    try:
        session_file.parent.mkdir(parents=True, exist_ok=True)
        session_file.write_text(data, encoding="utf-8")
    except OSError as exc:
        print(f"kitty-save-cwd-session: failed to write '{session_file}' ({exc})", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
