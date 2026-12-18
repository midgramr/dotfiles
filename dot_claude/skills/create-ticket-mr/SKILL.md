---
name: create-ticket-mr
description: For the Jira ticket of the current kitty session, create/switch to its branch, commit and push outstanding changes, and open a GitLab MR. Use when asked to "create the MR", "push this up", "ship this branch", or similar.
---

# Create the MR for the current ticket

## Ticket
Take it from the current kitty session. Its name is `<KEY>: <title>`:
`kitty @ ls | jq -r --argjson w "$KITTY_WINDOW_ID" '.[].tabs[] | select(any(.windows[]; .id==$w)) | [.. | .session_name? // empty] | unique[]'`
The ticket's notes are in `~/.local/share/kitty-sessions/notes/<KEY>.md`.
If no session matches, use the branch name instead (e.g. `kkz-DATPRD-5946-...` → `DATPRD-5946`). Link: `https://thetradedesk.atlassian.net/browse/<KEY>`.

## Steps
1. **Branch**: If the current branch already contains `<KEY>`, stay on it. Otherwise create and switch to
   `kkz-<KEY>-<short-kebab-slug-of-title>` (e.g. `kkz-DATPRD-5946-migrate-rtb-to-uc`) with `git switch -c`,
   or `git switch` to it if it already exists. Uncommitted changes carry over.
2. **Commit**: If `git status --porcelain` shows changes, `git add -A` and commit with a concise message
   prefixed `<KEY>: ` describing the diff. Don't stage obvious junk (e.g. `__pycache__`, secrets); ask if unsure.
3. **Push**: `git push -u origin HEAD`.
4. **MR**: If `glab mr list --source-branch "$(git branch --show-current)"` shows none, create one:
   `glab mr create --title "<KEY>: <title>" --description "$desc" --target-branch main --remove-source-branch --yes`
   with this description (summary from the diff vs `origin/main` and the ticket notes):
   ```
   https://thetradedesk.atlassian.net/browse/<KEY>

   ## Changes
   - <short bullet per notable change>

   ## Testing

   ```
   Leave the Testing section empty. Return the MR URL.
