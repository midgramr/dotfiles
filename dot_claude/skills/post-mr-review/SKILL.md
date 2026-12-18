---
name: post-mr-review
description: Post an MR review request to #scrum-data-products on Slack, with the Jira ticket, the MR(s) (including any related airflow-dags MR), an optional reviewer mention and a one-sentence summary. Use when asked to "post the MR to slack", "ask for review in scrum-data-products", or similar.
---

# Post MR review request to #scrum-data-products

## Ticket
Take it from the current herdr workspace. Its label is the ticket key (e.g. `DATPRD-5946`); get the title from Jira:
`herdr workspace get "$HERDR_WORKSPACE_ID" | jq -r .result.workspace.label`
The ticket's notes are in `~/.local/share/kitty-sessions/notes/<KEY>.md`. Read them for the summary.
If the label is not a ticket key, use the branch name instead (e.g. `kkz-DATPRD-5946-...` → `DATPRD-5946`). Link: `https://thetradedesk.atlassian.net/browse/<KEY>`.

## Gather
1. **Ticket**: from above.
2. **Repo MR**: `glab mr list --source-branch "$(git branch --show-current)"` in the current repo (or use the MR just created).
3. **Related airflow MR** (if any): `glab mr list -R thetradedesk/airflow-dags --search <KEY>` — note the project is actually `thetradedesk/teams/dataproc/airflow-dags`, so link as `https://gitlab.adsrvr.org/thetradedesk/teams/dataproc/airflow-dags/-/merge_requests/<IID>`.
4. **Summary**: one sentence from the diff/MR description.
5. **Reviewer**: only tag someone if the user specifically asks. Known IDs: Alex Turc `<@W017P5DBLTZ>`, Adam Sugarman `<@U02JCD80BR7>`, Rehaan Mehta `<@U03AN5A590S>`.

Optionally skim recent messages in #scrum-data-products (channel `C021PK3QL72`) via `slack_read_channel` to match current format.

## Format
```
Ticket: https://thetradedesk.atlassian.net/browse/KEY
<Repo> MR: https://gitlab.adsrvr.org/...
Airflow MR: https://gitlab.adsrvr.org/...
One-sentence summary
```
Use raw URLs, never `<url|label>` embedded links. Prefix the summary with `<@ID> ` only if the user requested a tag.
Omit the Airflow line if none exists; label each MR line by repo when there are several.

## Confirm
Show the user the exact draft message and ask for confirmation before posting. Apply any requested edits and re-confirm. Never post without explicit approval.

## Send
Once approved, post with `slack_send_message` to `C021PK3QL72` and return the message link.
