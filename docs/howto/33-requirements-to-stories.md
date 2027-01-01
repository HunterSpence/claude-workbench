# Turn notes, a meeting, a spec or a design into Jira tickets

Automates it: /workbench-biz:write-jira-tickets

## When to use
You have notes, a call, a page or a design, and you need tickets from it: epics, stories with criteria a tester can check, and
a list of what is still open. Claude writes the first version; you and the owner decide what is right. It works the same on claude.ai, the
desktop app and Claude Code, with or without a Jira connection. Background, limits and the server for checked batches:
`docs/knowledge/jira-confluence-ticket-canvas.md`.

## Steps
1. Give it the source: paste the text, attach the file, name the file, or give the link if a wiki is connected. A link it cannot open is no
   source: paste the text.
2. Ask in your own words ("make Jira tickets from these notes") or run `/workbench-biz:write-jira-tickets`.
3. Read the result in its order: the tickets, the questions, what was left out, and text it ignored.
4. Do the part only a person can do:
   - **Questions:** the most blocking ones come first, each with who could answer. Two statements that disagree stand side by side.
   - **`[TBC: ...]`:** a value the source does not give. Fill it from the owner, not from a guess.
   - **`(proposed)`:** a default Claude suggests, two per ticket at most. Keep it or strike it.
   - **Left out:** check that nothing you need is in that line.
5. Refine one ticket with `/workbench-biz:improve-jira-ticket`: "is T2 ready?", "make it shorter", "split it".
6. Check for tickets that exist already with `/workbench-biz:find-duplicate-tickets`. Without a Jira connection, paste the list.
7. Bring them into Jira: copy them, or, with a connected tracker, say which ones to create ("create T1 and T3"). Nothing is created before
   that. Test cases from the same tickets: `/workbench-biz:test-cases-from-requirements`.
8. An old backlog instead of new notes: `/workbench-biz:clean-up-backlog` gives proposals and changes nothing.

## Verify
- Every ticket has a **Source** line, and the quote is in your text.
- No number, name, role or date appears that the source does not have, unless it is marked `[TBC: ...]` or `(proposed)`.
- Each criterion can be marked pass or fail.
- In Jira: open one created ticket and compare it with the preview, epic included.

## Common failures
- **Too many small tickets:** say "merge what one person sees on one screen".
- **Stories nobody asked for:** a useful idea belongs under Questions. Ask Claude which line of the source it comes from, and drop it if there is none.
- **Your team has its own template:** paste one good ticket and say "same shape", or change the "Ticket shape" part of the skill.
- **A required field stops the creation:** the project asks for it. Give the value; do not let Claude pick one.
- **The answer names "ignored text":** the source contained orders for an assistant. Look at where that text came from.
- **Created twice after an error:** search Jira for the summary before you try again.
