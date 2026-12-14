#!/usr/bin/env python3
from __future__ import annotations

import argparse
import atexit
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")


def sessions_dir() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base / "kitty-sessions"


def active_sessions() -> list[dict]:
    try:
        result = subprocess.run(
            ["kitten", "@", "kitten", "kitty_session_state.py", "list"],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return []

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return []


def disk_sessions(base: Path) -> list[Path]:
    if not base.exists():
        return []
    return sorted(base.glob("*.kitty-session"))


def select_item(candidates: str, *, ansi: bool) -> tuple[str, int]:
    command = ["fzf", "--reverse", "--no-sort", "--prompt", "session > "]
    if ansi:
        command.insert(1, "--ansi")
    try:
        proc = subprocess.run(command, input=candidates, stdout=subprocess.PIPE, text=True)
    except FileNotFoundError:
        print("kitty-session-picker: fzf command not found", file=sys.stderr)
        return "", 1

    if proc.returncode != 0:
        return "", 2

    return proc.stdout.strip(), 0


def close_launcher_window(window_id: str | None) -> None:
    if not window_id:
        return
    subprocess.run(
        ["kitty", "@", "close-window", "--match", f"id:{window_id}"],
        check=False,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kitty-session-picker",
        description="Pick from sessions loaded in kitty or saved on disk.",
    )
    parser.add_argument("--ansi", action="store_true", help="Enable ANSI formatting in fzf")
    parser.add_argument("-c", "--auto-close", action="store_true", help="Close window on selection")
    return parser


def label(text: str, ansi: bool) -> str:
    return f"\x1b[1m{text}\x1b[0m" if ansi else text


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv[1:])

    if args.auto_close:
        atexit.register(close_launcher_window, os.environ.get("KITTY_WINDOW_ID"))

    active = [entry for entry in active_sessions() if entry.get("path")]
    active_names = {entry["name"] for entry in active}
    disk = disk_sessions(sessions_dir())

    active_label = label("[active]", args.ansi)
    session_label = label("[session]", args.ansi)

    entries: list[tuple[str, str]] = []
    for entry in active:
        entries.append((f"{active_label} {entry['name']}", entry["path"]))
    for session_file in disk:
        if session_file.stem not in active_names:
            entries.append((f"{session_label} {session_file.stem}", str(session_file)))

    if not entries:
        print("kitty-session-picker: no sessions found", file=sys.stderr)
        return 1

    candidates = "\n".join(entry_label for entry_label, _ in entries)
    selection, status = select_item(candidates, ansi=args.ansi)
    if status != 0:
        return status

    if not selection:
        print("kitty-session-picker: no session selected", file=sys.stderr)
        return 1

    selection_plain = ANSI_ESCAPE_RE.sub("", selection)
    path = next(
        (entry_path for entry_label, entry_path in entries if ANSI_ESCAPE_RE.sub("", entry_label) == selection_plain),
        None,
    )
    if path is None:
        print("kitty-session-picker: selection could not be resolved", file=sys.stderr)
        return 1

    try:
        result = subprocess.run(
            ["kitten", "@", "action", "goto_session", path],
            check=False,
        )
    except FileNotFoundError:
        print("kitty-session-picker: kitten command not found", file=sys.stderr)
        return 1

    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv))
