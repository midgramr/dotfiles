#!/usr/bin/env python3
from __future__ import annotations

import glob
import json
import os
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path


def log_path() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base / "kitty-sessions" / "save.log"


def log(message: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {message}"
    print(line)
    path = log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def kitty_sockets() -> list[str]:
    sockets = []
    for path in glob.glob(os.path.join(tempfile.gettempdir(), "kitty-*")):
        try:
            if stat.S_ISSOCK(os.stat(path).st_mode):
                sockets.append(f"unix:{path}")
        except OSError:
            continue
    return sockets


def save_socket(socket: str) -> None:
    try:
        result = subprocess.run(
            ["kitty", "@", "--to", socket, "kitten", "kitty_session_state.py", "save", "--use-foreground-process"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except FileNotFoundError:
        log("kitty command not found")
        return

    if result.returncode != 0:
        log(f"{socket}: save failed: {result.stderr.strip()}")
        return

    try:
        saved = json.loads(result.stdout).get("saved", [])
    except json.JSONDecodeError:
        saved = []

    if saved:
        for path in saved:
            log(f"{socket}: saved {path}")
    else:
        log(f"{socket}: no active sessions to save")


def main() -> int:
    sockets = kitty_sockets()
    if not sockets:
        return 0
    for socket in sockets:
        save_socket(socket)
    return 0


if __name__ == "__main__":
    sys.exit(main())
