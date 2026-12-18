---
name: datprd-ticket
description: Create a DATPRD Jira ticket parented to the current KLON epic and placed in the current monthly DATPRD sprint. Use for "create a DATPRD ticket", "file a ticket for this", or when a DATPRD ticket is needed for a branch/MR.
---

# Create DATPRD ticket

Follow the **`eng-shared:create-ticket`** skill (and its dependencies `atlassian` and
`jira-context`) for the whole flow, with the overrides below.

## Required inputs

If the user did not specify them, ask in a single batch for:

- **Ticket type** — e.g. Non-Customer Story, Customer Story, Bug, Tech Debt, Code Task.
- **Story points** — any number (e.g. 0.1, 0.5, 1).

Do not infer either one from context.

## Defaults

- **Project:** `DATPRD`.
- **Assignee:** the current user (`atlassianUserInfo`) unless someone else is named.
- **Parent:** the latest open KLON epic. Find it with:

  ```
  project = DATPRD AND issuetype = Epic AND summary ~ "KLON" AND statusCategory != Done ORDER BY created DESC
  ```

  Epics are named `KLON - DATPRD - <year> - Q<n>`. Pick the one with the highest year and
  quarter; if several share it, the most recently created. Archived/Done duplicates exist —
  never pick those.
- **Sprint:** the DATPRD sprint for the current month, named `DATPRD - <YYYY>-<MM> (<Mon>)`
  (e.g. `DATPRD - 2026-12 (Dec)`, board 144). Pass the exact name to `createJiraIssue`'s
  `assignToSprint`. If that name does not resolve, fall back to `assignToSprint: "active"` and
  report which sprint was used.

## Title and description

These override the `jira-context` length targets.

- **Title:** at most ~8 words, verb-first, no file or class names unless essential
  (e.g. `Speed up user clustering segment reads`).
- **Description:** 2–4 short bullets or sentences: the problem, then what to change.
  Skip metrics, file counts, out-of-scope/follow-up sections and headings unless the user
  asks for them.

Show the resolved parent and sprint in the confirmation step before creating.
