#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

JIRA_URL = "https://thetradedesk.atlassian.net"
JQL = 'assignee = currentUser() AND status in ("Open", "Design", "In Progress") AND issuetype != Epic'
DONE_STATUSES = '("Dev Complete", "Approved")'
TICKET_PATTERN = re.compile(r"^([A-Z][A-Z0-9]+-\d+)(?::|$)")
FIELDS = "summary,status,issuetype,priority,parent,reporter,labels,description"
SECRETS_FILE = Path.home() / ".config" / "fish" / "conf.d" / "secrets.fish"
TEMPLATE = Path(__file__).with_name("default.kitty-session")


def session_dir() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME")
    base_dir = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base_dir / "kitty-sessions"


def token_from_secrets() -> str | None:
    try:
        text = SECRETS_FILE.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"ATLASSIAN_API_TOKEN\s+['\"]?([^'\"\s]+)", text)
    return match.group(1) if match else None


def atlassian_email() -> str:
    email = os.environ.get("ATLASSIAN_EMAIL")
    if email:
        return email
    return subprocess.run(
        ["git", "config", "--global", "user.email"], stdout=subprocess.PIPE, text=True, check=True
    ).stdout.strip()


def notes_dir() -> Path:
    return session_dir() / "notes"


def search(email: str, token: str, jql: str) -> list[dict]:
    query = urllib.parse.urlencode({"jql": jql, "fields": FIELDS, "maxResults": 100})
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    request = urllib.request.Request(
        f"{JIRA_URL}/rest/api/3/search/jql?{query}",
        headers={"Authorization": f"Basic {auth}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["issues"]


def fetch_tickets(jql: str) -> list[dict]:
    email = atlassian_email()
    token = os.environ.get("ATLASSIAN_API_TOKEN") or token_from_secrets()
    if not token:
        raise RuntimeError("ATLASSIAN_API_TOKEN not set")
    try:
        return search(email, token, jql)
    except urllib.error.HTTPError as exc:
        # The environment may hold a stale token; re-read it from the secrets file and retry once.
        refreshed = token_from_secrets()
        if exc.code != 401 or not refreshed or refreshed == token:
            raise
        return search(email, refreshed, jql)


def browse_url(key: str) -> str:
    return f"{JIRA_URL}/browse/{key}"


def adf_to_markdown(node: dict, depth: int = 0) -> str:
    kind = node.get("type")
    children = node.get("content", [])
    if kind == "text":
        text = node.get("text", "")
        for mark in node.get("marks", []):
            if mark["type"] == "link":
                text = f"[{text}]({mark['attrs']['href']})"
            elif mark["type"] == "code":
                text = f"`{text}`"
            elif mark["type"] == "strong":
                text = f"**{text}**"
            elif mark["type"] == "em":
                text = f"*{text}*"
        return text
    if kind == "hardBreak":
        return "\n"
    if kind in ("inlineCard", "blockCard", "embedCard"):
        url = node.get("attrs", {}).get("url", "")
        return f"<{url}>"
    if kind == "mention":
        return node.get("attrs", {}).get("text", "")
    if kind == "emoji":
        return node.get("attrs", {}).get("text", "")
    inner = "".join(adf_to_markdown(c, depth) for c in children)
    if kind == "paragraph":
        return inner + "\n\n"
    if kind == "heading":
        return "#" * (node["attrs"].get("level", 1) + 2) + f" {inner}\n\n"
    if kind == "codeBlock":
        return f"```{node.get('attrs', {}).get('language', '')}\n{inner}\n```\n\n"
    if kind == "blockquote":
        return "".join(f"> {line}\n" for line in inner.strip().splitlines()) + "\n"
    if kind in ("bulletList", "orderedList"):
        lines = []
        for i, item in enumerate(children, 1):
            marker = f"{i}." if kind == "orderedList" else "-"
            body = "".join(adf_to_markdown(c, depth + 1) for c in item.get("content", [])).strip()
            lines.append("  " * depth + f"{marker} {body}")
        return "\n".join(lines) + ("\n" if depth else "\n\n")
    if kind == "rule":
        return "---\n\n"
    return inner


def write_note(issue: dict) -> Path:
    key, fields = issue["key"], issue["fields"]
    lines = [f"# [{key}]({browse_url(key)}): {fields['summary']}", ""]
    if fields.get("parent"):
        parent = fields["parent"]
        lines.append(f"- **Parent:** [{parent['key']}]({browse_url(parent['key'])}): {parent['fields']['summary']}")
    for label, field in (("Type", "issuetype"), ("Status", "status"), ("Priority", "priority")):
        if fields.get(field):
            lines.append(f"- **{label}:** {fields[field]['name']}")
    if fields.get("reporter"):
        lines.append(f"- **Reporter:** {fields['reporter']['displayName']}")
    if fields.get("labels"):
        lines.append(f"- **Labels:** {', '.join(fields['labels'])}")
    lines += ["", "## Description", ""]
    description = fields.get("description")
    lines.append(adf_to_markdown(description).strip() if description else "_No description_")
    note = notes_dir() / f"{key}.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return note


def ticket_of(path: Path) -> str | None:
    match = TICKET_PATTERN.match(path.stem)
    return match.group(1) if match else None


def create_sessions(issues: list[dict]) -> None:
    directory = session_dir()
    directory.mkdir(parents=True, exist_ok=True)
    template = TEMPLATE.read_text(encoding="utf-8")
    existing = {ticket_of(p) for p in directory.glob("*.kitty-session")}
    for issue in issues:
        key = issue["key"]
        note = write_note(issue)
        if key in existing:
            continue
        name = f"{key}: {issue['fields']['summary']}".replace("/", "-")
        session_file = directory / f"{name}.kitty-session"
        note_tab = f'new_tab {key} notes\ncd {notes_dir()}\nlaunch --title "{key} notes" nvim {note}\n\n'
        session_file.write_text(
            note_tab + template.replace("@@session-path@@", str(Path.home())).replace("@@session@@", name),
            encoding="utf-8",
        )
        print(f"Created session {session_file}")


def delete_done_sessions() -> None:
    directory = session_dir()
    existing = {ticket_of(p): p for p in directory.glob("*.kitty-session") if ticket_of(p)}
    if not existing:
        return
    done = fetch_tickets(f"key in ({', '.join(existing)}) AND status in {DONE_STATUSES}")
    for issue in done:
        key = issue["key"]
        existing[key].unlink(missing_ok=True)
        (notes_dir() / f"{key}.md").unlink(missing_ok=True)
        print(f"Deleted session {key}")


def kitty_sockets() -> list[str]:
    if os.environ.get("KITTY_LISTEN_ON"):
        return [os.environ["KITTY_LISTEN_ON"]]
    with open("/proc/net/unix", encoding="utf-8") as f:
        names = {line.split()[-1] for line in f if re.search(r"@kitty-\d+$", line.strip())}
    return [f"unix:{name}" for name in sorted(names)]


def save_sessions() -> None:
    directory = session_dir()
    for socket in kitty_sockets():
        result = subprocess.run(
            ["kitten", "@", "--to", socket, "ls"], stdout=subprocess.PIPE, text=True
        )
        if result.returncode != 0:
            continue
        names = {
            window.get("session_name")
            for os_window in json.loads(result.stdout)
            for tab in os_window["tabs"]
            for window in tab["windows"]
        }
        for name in sorted(n for n in names if n):
            subprocess.run(
                [
                    "kitten", "@", "--to", socket, "action", "save_as_session",
                    "--save-only", "--use-foreground-process",
                    shlex.quote(f"--match=session:^{re.escape(name)}$"),
                    shlex.quote(str(directory / f"{name}.kitty-session")),
                ],
                check=False,
            )
            print(f"Saved session {name}")


def main() -> int:
    try:
        create_sessions(fetch_tickets(JQL))
    except Exception as exc:
        print(f"kitty-jira-sessions: failed to sync Jira tickets ({exc})", file=sys.stderr)
    save_sessions()
    try:
        delete_done_sessions()
    except Exception as exc:
        print(f"kitty-jira-sessions: failed to delete done sessions ({exc})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
