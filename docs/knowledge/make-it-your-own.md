---
title: Make the kit your own
topic: repo
summary: How a machine with its own setup audits this repository and builds its own version - one command that compares everything, four ways to use a piece (read, adapt, take, skip), and per piece what you may change freely and what has to stay for its test results to hold.
when: Your setup is different on purpose and you want the ideas without the exact files.
status: current
tested: 2027-01-01
evidence: none
applies_to: [claude-code, codex]
take: [tools/take.py]
---
# Make the kit your own

## In short
- Nothing here has to be copied. **The articles explain each piece well enough to build it again in your own shape.** The files are one worked example.
- Your setup is the base. The kit is a shelf beside it.
- One command shows where you stand: `take.py ... audit` ([UPDATE.md](../../UPDATE.md), step 2). It reads names and hashes and changes nothing.
- When you adapt a piece, keep its **core** (table below) and change the rest. Drop the core, and our numbers no longer say anything about yours.

## Four ways to use a piece
| Way | When | What you do |
|---|---|---|
| **Read** | You have something for the job, or only want the finding | Read "In short" and "When it fits". Nothing is copied |
| **Adapt** | The idea is right, the shape is not: other folders, names, agents, language, rules | Write your own version beside your own files, with the core kept. Test it. Write down what differs and why |
| **Take** | You have nothing for the job, or ours is clearly better | Copy the files as they are ([UPDATE.md](../../UPDATE.md), step 4) |
| **Skip** | No such work here, a company rule, no measured gain | Write it down, so nobody proposes it again |

Adapt is the normal case on a machine that is already in use. It is not the lesser one.

## What is core, and what is yours
| Piece | Keep, or the result is another one | Change freely |
|---|---|---|
| Save (`save`) | one writer for the state file with a merge; a journal that is only appended; a scan for credentials before every write; old values marked, not silently replaced | folders, file names, headings, size limits, what counts as worth saving, where it is stored (a wiki, a repository) |
| Notes search (`find`, `kb_search`) | the agent may search again in other words, then grep and read; a stale index says so | the index, the ranking, the fields; plain search is enough for a few hundred notes |
| Search by meaning | the pinned model file and its hash | whether you use it at all: it was a tie on our notes |
| Knowledge graph | the kill test first: count what is left to find | everything else; most note collections need none |
| Models and effort | the last check runs on a strong model, and not in the head that built it | every model name; take what your company allows |
| `cascade` (fix and build) | root cause before the fix; a test that failed first; somebody else verifies | phases, agents, how many run at once |
| `mission` (whole jobs) | the script decides; checks only read; the list is frozen; nobody judges their own work | agent names, limits, the hand-back |
| `research` | pages are opened, not quoted from a result list; claims are labelled; a second check of the claims the answer rests on | tiers, number of agents, report form |
| Hooks | prove a change by replay, count lost refusals, set a time limit, say what to do instead | every rule: take yours from your own error log |
| Ticket skills | nothing is invented; a duplicate check; a person confirms before anything is written | fields, template, tone, project rules: your team's always win |
| Decks and PDFs | look at every rendered page; run the checker | template, colours, fonts, layouts |
| `setup-audit` | reads first, proposes, changes after a yes | what you check and how often |

## How to adapt one
1. Read the article and its test page. Note the core from the table.
2. Look at what is here for the same job. Keep its name and its place; a second skill for the same job costs tokens in every session and the agent picks the wrong one.
3. Write the change into **your** file. Leave out what this machine does not need: a shorter skill is a better one.
4. Test it on two or three real cases of your own, before and after. A tie means: keep the simpler one.
5. Write one line in `workbench-local.md` (`adapted`, what differs, why, which commit you read). The next audit then shows a known difference and not a fault.

## Questions worth asking first
- What goes wrong here most often? Start there, not with the newest piece.
- What is loaded in every session and not used? Taking away is an upgrade too ([Token savings](token-savings.md)).
- What does the company already provide (search, review, ticket rules)? Do not rebuild it.

## With GPT / Codex
The same. Folders and formats: [Claude and GPT from one source](claude-and-gpt.md).

## Known limits
- `audit` compares by name. Your own skill with another name for the same job shows up under "only here": that pair you have to see yourself.
- "Different" says nothing about better.
