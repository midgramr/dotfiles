---
name: publish-design-doc
description: Publish a design doc / design speclet to Confluence using the latest TTD R&D Design Speclet template. Use for "write a design doc", "create a speclet", "publish this plan to Confluence", or turning a migration/implementation plan into a design doc.
---

# Publish design doc

Follow **`mcp-guardrails:atlassian-guardrails`** (creating one page is Tier 4: say what you're
about to create, then proceed) and **`eng-shared:atlassian`** for tool usage.

## Required inputs

If the user did not specify them, ask in a single batch (AskUserQuestion) for:

- **Publish location**: a parent page URL/ID, or a space. Never guess or default the location.
- **Title**, if not obvious from the request.

## Template

Use the latest R&D template, `[Template] Design Speclet` in the WHY space
(page `577634314`). Re-read it with `getConfluenceContent` (`detail: full`, `content_format: html`)
each time rather than relying on memory, in case it changed. Team-specific variants (NET, Feeds)
are only used when the user asks for them.

Keep every template section and its numbering (§ 0–§ 6), including the TOC macro. Fill in
sections from the conversation; for sections with nothing to say write "None" / "N/A", and leave
unknown people, Jira epics and Slack channels as `<span data-type="placeholder">TBD</span>`.
Never invent Atlassian account IDs for mentions; use plain text.

Link every reference to specific lines of code to GitLab, pinned to a commit so line numbers
stay valid: `https://gitlab.adsrvr.org/<group>/<repo>/-/blob/<full-sha>/<path>#L<start>-<end>`.
For the local repo use `git rev-parse HEAD` and `git remote get-url origin`; for other repos use
the revision Sourcegraph returned. Put the link on the `File.cs:123` or `:123` text as a plain
`<a href>`, not wrapped around `<code>` (Confluence drops the code style inside links).

Emphasise what the template emphasises: risks (each mapped to tests), the test plan, the
deployment plan and success criteria. Put open questions in § 0.3 with a status lozenge.

## Publishing

1. Resolve the parent: `getConfluenceContent` on the location to get its `spaceId` and ID.
2. Read the format guide before writing: `executeRead` `getContentFormatGuide` with
   `toolName: createConfluencePage`, then the `page-html/v1/embeddings` reference.
3. Create with `createConfluenceContent`, `contentType: page` (the template is a classic page),
   HTML body, `parent: { spaceId, parentContentId }`.
4. Report the full page URL (`baseUrl` + `webUrl`) and list any placeholders the user still needs
   to fill in.
