---
name: plan-slack-summary
description: Turn an implementation plan (plan file, ticket plan, or work just done) into a short, human-sounding Slack message addressed to a team channel. Use for "summarize this plan for Slack", "write a channel update", "make this a Slack message", or "turn the plan into a heads-up post".
---

# Plan → Slack summary

Write a channel post that reads like the user wrote it themselves. Save it to the path the user
gives. If they don't give one, save it next to the worktree, outside the repo (e.g.
`<worktree>/../<TICKET>-plan.md`), so it is never committed. Don't post it anywhere: the user posts it.

## Mode: update or proposal

Pick one before writing. If the request doesn't make it clear, ask.

- **Update** (default when the work is done or in progress): write in the past or present tense.
  For example "I added…", "This change makes us…".
- **Proposal** (when the code is owned by other teams, or the user wants owners to be able to pick
  it up): phrase every change as proposed, never as done. For example "I'm proposing…", "would
  write…", "the idea is to add…", "would cover…". Open by saying it touches code the channel owns
  and you want their input. Keep enough detail (flag name, new methods, what stays untouched, test
  coverage) that an owner could implement it themselves. Close by inviting them to pick it up or
  let you take it, and to flag anything that looks off. Don't mention that code already exists on a
  branch unless the user asks.

## Voice

- Address the channel directly in the first person: "Hey all, quick heads-up on…". Write "I added…"
  and "we go through…", not "This change adds…".
- Write plain conversational prose, not a spec. Short paragraphs, with bullets only for the list
  of behaviour changes.
- End with one friendly line, e.g. offering to answer questions. If the line mentions an MR and none
  exists yet, tell the user to adjust it.

## The opening line must stand alone

Assume the reader knows nothing about the project. Say what is changing and why in everyday
words before naming the ticket. Don't open with design-doc section numbers, epic names or
internal shorthand. Bad: "Quick heads-up on DATPRD-5969, the next step in Seed Audience Removal
(§2.1.1)". Good: "Quick heads-up on a change to how campaigns get their seeds. We're working on
no longer creating a hidden 'seed audience' for every seed, and this ticket (DATPRD-5969) is the
piece that covers…"

## Structure

1. **Opening:** what is changing and why, in plain words, then the ticket key.
2. **Problem:** one short paragraph on what is broken or limited today.
3. **Rollout guard:** name the feature flag and say nothing changes until it is turned on. Skip this
   if there's no flag.
4. **Behaviour bullets:** what is different once the change is live, including impact on downstream
   consumers and any rule that is kept or newly enforced. Mark new checks as new.
5. **Code, in one paragraph:** name the main classes or methods added and say what was left
   untouched. Then one sentence on what the tests cover.
6. **Out of scope:** one line on what follow-up tickets will handle.
7. **Closing line.**

## Formatting (Slack mrkdwn)

- `*bold*` for the ticket key only. Don't use `**`, `#` headings or tables.
- `•` for bullets. Put code identifiers in backticks.
- Aim for about 150–250 words, and keep it skimmable.

## Leave out

- Test run status, build output, or "tests not run yet". This is a channel update, not a status report.
- File paths, line numbers, per-method signatures, design-doc section references.
- Changelogs of the plan itself ("changes since first draft").
- Names of code owners or @mentions, unless the user asks for them.
