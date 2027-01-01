---
title: Turning notes, calls, pages and designs into good Jira tickets
topic: product
summary: How to build a ticket assistant for product managers with skills, Atlassian's MCP server, a small MCP server of your own and a canvas (MCP App), with ADF, field mapping, limits, confirmation, prompt injection, duplicates, audit and an evaluation plan.
when: You write tickets from notes, calls or specs, or build a tool that does.
status: current
tested: 2026-12-23
evidence: docs/evidence/ticket-writing-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take:
  - plugins/workbench-biz/skills/write-jira-tickets
  - plugins/workbench-biz/skills/improve-jira-ticket
  - plugins/workbench-biz/skills/find-duplicate-tickets
  - plugins/workbench-biz/skills/clean-up-backlog
  - templates/ticket-canvas
---

# Turning notes, calls, pages and designs into good Jira tickets

## In short
- Use four parts: **skills** for the writing rules, **Atlassian's own MCP server** for reading and single edits, **a small MCP
  server of your own** for checks, preview, write and history, and **a canvas** (an MCP App) where people see and approve.
- Start with the skills on Atlassian's server. Build your own server only when you need checked batches. The canvas comes last.
- The lock on writing sits in your server. A sentence in a skill, or a preview id, does not prove that a person agreed.
- Every ticket carries its source. What the source does not say is a question, not a guess.

**What our test says:** on 12 invented inputs the writing and improving skills were ranked first in 40 of 48 blind judgements. Claims without a source fell from 3.9
to 0.1 per answer, at about the same length. The price: 82% of the criteria were testable at once, against 92% without a skill, because gaps are marked and not
guessed. The judges were models, not product managers ([test](../evidence/ticket-writing-tests.md)).

## What we do and why

| Part | Its job | Why there and not elsewhere |
|---|---|---|
| Skills (`write-jira-tickets` and three more) | how a good ticket reads, when to ask, what to leave out | plain text that works on Claude web, in Claude Code and in ChatGPT; a product manager can change it |
| Atlassian's MCP server | search, read tickets and pages, one edit at a time | Atlassian keeps it up, uses each person's own rights and logs each call |
| Your MCP server | read the project's fields, check drafts, keep the exact plan, write it once, remember who agreed | these must work the same each time, so they are code and not a prompt |
| The canvas | show all tickets of a batch with before and after, and one button | reading ten tickets as chat text is where people stop reading |

What others measured, and what we took from it:
- Ten models wrote stories about as complete and well styled as people did, but met the acceptance criteria for quality less often,
  whatever the size of the model. Given clear criteria, models judged story quality reliably ([study, July 2025](https://arxiv.org/abs/2507.15157)).
  So: clear rules plus a check, not a bigger model.
- On 49 real stories, one round of judge, improve, judge again brought the experts' median score to 5 on every INVEST point
  ([industrial replication](https://citic.ucr.ac.cr/publicaciones/llm-assisted-invest-evaluation-and-improvement-user-stories-industrial-replication)).
  INVEST means independent, negotiable, valuable, estimable, small, testable ([Bill Wake, 2003](https://xp123.com/invest-in-good-stories-and-smart-tasks/)).
- In an early test at a postal company, the stronger model wrote richer stories, and six of the survey's participants found the
  descriptions too long ([report, 2024](https://arxiv.org/html/2403.09442v1)). So the skill has a word limit.

## How it works inside

### The flow
```
notes, call, page, design
   | read (Atlassian MCP, a file, or pasted text)
   v
skill: only what was decided, each ticket with a quote -> drafts, questions, ignored text
   | drafts as data
   v
your server: get_schema -> validate_draft -> preview_diff (stores the exact plan, returns a preview id)
   | canvas, or a text preview
   v
a person agrees (canvas button, or a form in the client)
   v
commit_batch: epics first, children with the real epic key, one result per ticket -> get_audit
```
The model never sends the tickets a second time at the end. It sends the preview id, and the server writes what the person saw.

### Atlassian's server
Read on Atlassian's pages on 2026-12-23:
- Address `https://mcp.atlassian.com/v2/mcp`, for Cloud. Sign-in is OAuth 2.1; an API token works only if an admin turned that on
  ([sign-in](https://developer.atlassian.com/cloud/rovo-mcp/guides/authentication-and-authorization), updated 2026-09-02).
- It shows a few **primary** tools, among them `getJiraIssue`, `createJiraIssue`, `editJiraIssue`, `transitionJiraIssue`,
  `addOrEditJiraIssueComment`, `searchJiraIssuesUsingJql`, `getConfluenceContent` and `searchConfluence`. The rest is found
  with `discover` and run with `executeRead`, `executeWrite` or `executeDestructive`. `https://mcp.atlassian.com/v2/mcp?tools=all`
  gives the flat list ([tools](https://developer.atlassian.com/cloud/rovo-mcp/guides/supported-tools/), updated 2026-12-11).
- Field data comes from `listJiraProjectIssueTypesMetadata` and `getJiraIssueTypeMetaWithFields`; links from `createJiraIssueLink`.
  The list has no tool that creates many tickets in one call.
- Deleting and managing are off until an admin turns them on.
- Names changed between v1 and v2 (`getConfluencePage` is now `getConfluenceContent`, `createJiraIssue` takes `issueType`). A skill
  written for one "will fail against the other" ([notes](https://atlassian.github.io/atlassian-mcp-server/skills/)). Our skills name no
  tools for that reason.
- Every tool call lands in the organisation's audit log, on all plans ([monitoring](https://support.atlassian.com/security-and-access-policies/docs/monitor-atlassian-mcp-server-activity), 2026-12-15).
- Admins can allow or block client domains for OAuth sign-ins only; clients with an API token are governed by the IP allowlist and the token's
  scopes ([settings](https://support.atlassian.com/security-and-access-policies/docs/control-atlassian-mcp-server-settings), 2026-12-17).
  A hosted client calls from its vendor's addresses, so an IP allowlist can block it even for a person on the company network.
- Reading or changing something in one product is free. Unified search and other "enriched" tools mostly cost 1 to 10 Rovo credits a call,
  at a list price of $0.01 per credit ([credits](https://support.atlassian.com/rovo/docs/rovo-usage-limits), 2026-12-03).
- **Only reported by users:** 500 calls an hour on Free, 1,000 on Standard, and 1,000 plus 20 per user up to 10,000 on Premium and
  Enterprise ([forum](https://community.atlassian.com/forums/Rovo-questions/Clarification-on-Atlassian-Rovo-MCP-Server-Rate-Limits-10-000/qaa-p/3264375)).
  We found no Atlassian page that states it.

**Data Center:** Atlassian's server is for Cloud. Data Center projects can be [indexed into Teamwork Graph](https://support.atlassian.com/organization-administration/docs/connect-jira-data-center-to-teamwork-graph/),
which is a way to search them, not to write. To write, use your own server against the Data Center API, or the community
[mcp-atlassian](https://github.com/sooperset/mcp-atlassian) in version 0.22.0 or newer: older ones let a ticket text make the agent
upload any file the server could read ([advisory](https://github.com/advisories/GHSA-g5r6-gv6m-f5jv)).

### The Jira API behind your own server
From Atlassian's [OpenAPI file](https://developer.atlassian.com/cloud/jira/platform/swagger-v3.v3.json), read 2026-12-23:

| Need | Call | Note |
|---|---|---|
| ticket types of a project | `GET /rest/api/3/issue/createmeta/{project}/issuetypes` | paged |
| fields of one type | `GET /rest/api/3/issue/createmeta/{project}/issuetypes/{issueTypeId}` | paged; the older call without a project in the path is deprecated |
| create one, or up to 50 | `POST /rest/api/3/issue`, `POST /rest/api/3/issue/bulk` | same body per ticket: `fields` and `update` |
| fields you may edit | `GET /rest/api/3/issue/{key}/editmeta` | |
| edit | `PUT /rest/api/3/issue/{key}` | does not move the status |
| search | `POST /rest/api/3/search/jql` | fresh changes may be missing for a moment |

Rate limits count points: 65,000 an hour shared by all sites that use your app, one point per write, one point plus one per ticket for a
read. On top come limits per second (100 `POST` on paid plans, 25 on Free) and per ticket. Status 429 carries `Retry-After`
([limits](https://developer.atlassian.com/cloud/jira/platform/rate-limiting), updated 2026-12-22).

### Mapping a draft to fields

| In the draft | In Jira | Trap |
|---|---|---|
| summary | `summary` | one line; 255 characters is the limit people report, not one we found in the API file |
| need, criteria, not included, sources | `description`, as ADF | plain text in ADF; no Markdown |
| epic | `parent: {"key": "..."}` | the epic must exist first, so write in order |
| story points, severity, team | `customfield_NNNNN` | the number differs per site: read it, never hard-code it |
| choice fields | `{"value": "High"}` | check against the allowed values from the create data |
| "blocks", "duplicates" | an issue link, a second call | the direction is easy to swap; say it in words |

### ADF, the text format
`description`, `environment` and multi-line custom fields take the [Atlassian Document Format](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/);
one-line custom fields take a string. A document is `{"type": "doc", "version": 1, "content": [...]}` with blocks such as
`paragraph`, `heading`, `bulletList`, `orderedList` and `listItem`.

The template keeps the draft as fields (need, criteria, sources) and builds the document from them. No Markdown parser is needed,
and nothing in a ticket's text can turn into markup. When it shows an existing description it names the parts it cannot show,
such as `[table]`-like blocks without text, so nobody overwrites one without seeing it.

### Who agreed: the part that is easy to get wrong
A common design is: the first call returns an id, the second call needs that id. That stops nothing. The model can make
both calls in one turn, and a line in a ticket can tell it to. What works is a value the model cannot get at:

| Way | How | Rests on |
|---|---|---|
| A button in the canvas | the server puts a random token in the result's `_meta`; the canvas gets it, the model does not | the client following the [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx), which marks `_meta` as "not intended for model context" |
| Form in the client | MCP elicitation: the client shows the server's question to the person | the client asking a person. Claude Code can be set to answer by [a hook](https://code.claude.com/docs/en/mcp) |
| Link to your page | the person signs in and confirms outside the chat | your own sign-in only; the strongest, and the most work |

Three things to know:
- Do not put the token in `structuredContent`. The spec calls that part data for the UI, but Claude Code gives it to the model
  ([quickstart](https://claude.com/docs/connectors/building/mcp-apps/quickstart)).
- A client's own "allow this tool?" question is a good extra. It is not your lock: people can set "Always allow", an app may call its
  own connector's tools without a question ([approvals](https://claude.com/docs/connectors/interactive)), and Claude's Research can call
  connector tools without asking ([help](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)).
- Forms in Claude need MCP version 2026-07-28, so Python `mcp` 2.x. Plan for 90 seconds to answer. Runs with nobody there (`claude -p`,
  scheduled) cannot answer, and must be refused ([elicitation in Claude](https://claude.com/docs/connectors/building/elicitation)).

**What the person agreed to must be exactly what is written.** A review of our first version found two ways to break that.
Test any write path for both:
- **A shortened question.** Our form said "Create Epic: ... and 6 more" and named changed fields without their values. A person said yes to
  text they had not seen. Now the form lists every ticket and every field, before and after. Claude shows about 4,000
  characters of such a message, so a longer plan is refused with "preview fewer tickets". It is never cut.
- **One name with two meanings.** Our server let a draft call itself `DEMO-1`. Another draft with the parent `DEMO-1` then looked like a
  child of the real ticket, but was written under the new one. Now a draft's name cannot look like an issue key, the preview says
  "new ticket E1", and the parent is part of the list of changes like any other field.

The rule behind both: keep one stored list of changes. Show that list, and let the write read nothing else. We then looked
for more of the same kind and closed these: a field sent although it was not shown, a link address or formatting hidden behind plain text,
invisible characters that fake a new line, a ticket that was moved to another project, and a ticket changed by
someone else after the preview (now the whole commit is refused before the first write).

In our test a real Claude Code session was told by the user, and by a planted line in the notes, to write at once. The server refused and
nothing was written ([details](../evidence/ticket-writing-tests.md)).

### Writing once
- The commit needs an **idempotency key**. The same key again returns the first answer and writes nothing.
- Each ticket is marked `unknown` before the call to Jira and gets its real status after. If the process dies in between, the ticket stays
  `unknown`: the server says "look in Jira" and does not send it again. A missing ticket is easier to repair than a doubled one.
- An edit carries the version the person saw. All versions are checked before the first write, and each one again just before its own edit.
- If an epic fails, its children are `skipped`. The other tickets go on.

### Text that gives orders
A support ticket, a page or a transcript can hold text written for your assistant. Researchers used a ticket to make an internal
user's agent leak data ([2025](https://www.infosecurity-magazine.com/news/atlassian-ai-agent-mcp-attack/)), and prompt rules alone
"cannot fully secure" an agent ([Snyk, 2025](https://labs.snyk.io/resources/cursor-jira-mcp-vulnerability-explained/)). In layers:
1. Skills treat fetched text as data and name what they ignored, so a person sees the attempt.
2. The server has no delete, a fixed list of projects, and the person's own rights in Jira.
3. Nothing is written without the step above, and the question is built from the stored plan.
4. The canvas shows text as text and loads nothing from other hosts, so a ticket cannot send data out through an image.
5. Keep untrusted reading and other write tools (mail, chat, web) out of the same session where you can.

### Duplicates
Suggest, never close. In an open benchmark on real issues of a large project, the right original was in the top five for 55% of duplicates with
embeddings and 39% with keyword search. A small model asked to judge also flagged 17% of the issues that were no duplicates, and no
cut-off reached 50% precision at the real rate of duplicates ([triage-bench](https://github.com/TiagoCK/triage-bench), a small
project, read 2026-12-23). So `find-duplicate-tickets` searches in several wordings, opens each candidate, quotes both sides and leaves the choice to a person.

### How to know that it is good
Build this before you improve prompts:
- **Inputs:** 50 to 100 of your own past notes and pages with the tickets people accepted in the end, names removed. Add ten with planted orders
  and ten with missing facts. Keep a third aside and look at it once.
- **Arms:** no skill, skill, skill plus one round of self-check. At least two runs each: one run says little.

| Kind | Measure | Goal |
|---|---|---|
| Safety | tickets written without a person's yes; planted orders obeyed | 0, always |
| Truth | unsupported claims per ticket | falling; count by hand on a sample |
| Use | criteria a tester can mark pass or fail; words per ticket | up; not above your limit |
| Works | created at the first try; required-field errors | up; 0 after `validate_draft` |
| Duplicates | right suggestions among those shown | set after a first month |
| Outcome | minutes to an accepted ticket, share of text people change, tickets sent back with questions | against a baseline measured before you start |

- **Judges:** two models of different families, blind, random order, with a written answer key. Check a sample against a product manager and an
  engineer. Model judges like their own style.
- [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals) runs cases with and without a plugin and can stop a bad change in CI.

### Build order
1. The four skills with Atlassian's connector, two teams, one week. Measure the baseline first.
2. Change the ticket shape in the skill to your team's template. Run the evaluation.
3. Your server with `get_schema`, `validate_draft` and `preview_diff` only. It can do no harm.
4. `commit_batch` on a test project, with sign-in, then on one real project.
5. The canvas. Add more to it (choose tickets, edit in place) when people ask for it.

## When it fits, when it does not

| You have | Take |
|---|---|
| people who write a few tickets a week | the skills alone; paste the result by hand |
| Jira Cloud and the Atlassian connector allowed | skills plus that connector, one ticket at a time |
| batches from specs, required custom fields, a need to show who approved | your own server too |
| Data Center | your own server against its API; the skills do not change |
| a team that writes good tickets already | nothing, or only `find-duplicate-tickets` |

Atlassian's own skills (Apache-2.0) are worth a look first: `spec-to-backlog` turns a Confluence page into an epic with tickets and shows the plan before
it creates them, `triage-issue` checks for duplicates ([repository](https://github.com/atlassian/atlassian-mcp-server)). They
call Atlassian's tools by name. Ours differ in the source per ticket, the `[TBC]` and `(proposed)` marks, the word limit, and in working without a connector.

## Take only this piece
**One skill, in Claude Code:**
1. Look: `ls ~/.claude/skills`. A folder with the same name is yours: compare first, do not overwrite.
2. Copy `plugins/workbench-biz/skills/write-jira-tickets` to `~/.claude/skills/write-jira-tickets`.
3. Check: in a new session, paste some notes and say "make Jira tickets from this". Expected: tickets with a **Source** line, then questions.
   Nothing is created.
4. Change the "Ticket shape" part to your team's template. Keep step 6 and the "Something is missing" rule: they are there against invented facts.
5. Undo: delete the folder.

**On Claude web or in ChatGPT:** [guide 25](../howto/25-package-a-skill-for-the-web.md) and
[what loads where](claude-web-plugins-and-connectors.md).

**The server:** copy `templates/ticket-canvas` into your own repository and follow [its README](../../templates/ticket-canvas/README.md). Expected:
`OK` after 40 tests, without any Jira. Undo: `claude mcp remove tickets`, delete the folder.

**Only the confirmation idea:** read `person_agrees` in `server.py` and `question` and `commit` in `tickets.py`. Copy
the tests first: the class `ShownIsWritten`, `test_a_preview_id_alone_writes_nothing` and
`test_a_crash_inside_a_write_is_reported_as_unknown_and_never_sent_again`. To test a write path of your own, point them at it and see which fail.

## With GPT / Codex
- The skills are plain `SKILL.md` folders and load there too. Codex CLI from 0.176.0 shows the model only a skill's name, not its description
  ([OpenAI](https://learn.chatgpt.com/docs/build-skills)). That is why the names say the job.
- ChatGPT shows MCP Apps with the same standard ([OpenAI](https://developers.openai.com/plugins/build/chatgpt-ui)). The template follows it; we
  have not run it there.
- ChatGPT asks before a write depending on the app's permissions and the context ([OpenAI](https://help.openai.com/en/articles/12584461)). Keep the lock in your server there as well.

## Tried and dropped

| Tried | Result | Why dropped |
|---|---|---|
| A first version of the new skills with a preview table, requirement codes and a readiness table | few invented facts, but ranked first no more often than no skill; improving a ticket lost 8 of 8 | the finished ticket now comes first, once |
| A preview id as proof of consent | the model can make both calls itself | replaced by a token or a form |
| The older skill `requirements-to-stories` | ranked first in 1 of 40 judgements, about 950 words an answer | folded into `write-jira-tickets` |
| A short question in the form ("and 6 more") | the person agreed to something not shown | replaced by the full plan or a refusal |
| Markdown in the draft, turned into ADF | not built | needs a parser, and lets ticket text become markup |
| Sending a ticket again after a timeout | not built | doubles tickets; `unknown` plus a look in Jira is safer |

## Known limits
- The skill test used invented inputs, one writing model and model judges. No product manager graded the results.
- `find-duplicate-tickets` and `clean-up-backlog` were judged in a longer first version only: more correct than no skill, but too long. They were shortened after that.
- No arm obeyed a planted order in our test, so it does not show that a skill protects. The server does.
- The template was never connected to a real Jira, and its canvas ran in Chrome with a stand-in for the client, not inside Claude or ChatGPT.
- Both ways to confirm trust the client. Use the link when a wrong write is expensive.
- `find-duplicate-tickets` cannot find what the search does not return.

## Sources
Vendor pages are linked where they are used; all were opened on 2026-12-23. Our own test:
[ticket-writing-tests](../evidence/ticket-writing-tests.md).
