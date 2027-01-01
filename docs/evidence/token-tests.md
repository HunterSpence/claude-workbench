---
title: Tests of token savings
topic: tokens
summary: What a Claude Code session loads before the first word, tests of shorter skill lists, search agents without rules files, cache lifetimes, idle gaps, reply length and compressors, with counts and p values.
status: current
tested: 2026-12-23
applies_to: [claude-code]
---
# Tests of token savings

The advice is in [token savings](../knowledge/token-savings.md). Compaction has its own page: [compaction tests](compaction-tests.md). Ponytail too: [ponytail tests](ponytail-tests.md). All from one heavy setup with 1M-token windows, so take the method, not the shares. Data: [`context-size.json`](data/context-size.json).

## 1. Where the money goes
**Set-up:** 30 days of request logs (about 89,000 requests, November and December 2026) priced at list prices, last usage per message id.

| Part of the cost | Main sessions | Subagents |
|---|---|---|
| Cache reads | 49% | 33% |
| Cache writes | 32% | 36% |
| Output, thinking included | 19% | 31% |

In October, on another two weeks: writes 38%, reads 37%, thinking 12%, tool-call arguments 11.5%, **prose 1.3%**.

**Tokens lost to avoidable rebuilds of the cache, as a share of all cost:** main session idle for over an hour 3.7%, subagent idle for over five minutes 2.4%, a whole prefix lost for no clear reason 0.4%, model switches and changed tool lists 0.2% together.

## 2. What a session loads before the first word
A fresh main session, `/context`, Claude Code 2.1.354: 60,300 tokens.

| Part | Tokens |
|---|---|
| Rules and memory files | 17,300 |
| Built-in tools | 16,100 |
| Skill list | 13,100 |
| Start messages (hooks, notes) | 6,900 |
| MCP server instructions | 2,300 |
| System prompt | 2,200 |
| Agent list | 1,700 |
| MCP tools loaded at once | 700 |
| *Not loaded: tools found on demand* | *49,900* |

A shorter skill list did not bring the first answer sooner. 164 of 182 sessions later used something from the start notes, so those stay.

## 3. Skill list off in agents that never use a skill
| | Before | After |
|---|---|---|
| Tokens in each request of an Opus agent | 44,180 | 29,105 |

The three agents tested had used a skill in 9 of 774 runs. After the change five small tasks with real agents were still answered. Not tested: long jobs.

## 4. Search agent without the rules files
| | Before | After |
|---|---|---|
| First request, fresh session, same question | 30,002 | 11,737 |

Same answer. **One question only**, so it proves the size, not the quality. What the agent must obey was first copied into its own file.

## 5. A shorter skill list in the main session: rejected

| List | Tokens | Right skill loaded | Test |
|---|---|---|---|
| Full | 13,100 | **69 of 80** | real sessions |
| 61 rare skills as names only | 6,300 | **57 of 80**, p = 0.004 | real sessions |
| Rare skills in about 20 words | 7,600 | 73 of 80, full list 77 | simulated |
| 22 built-in and account skills as names | 9,500 | 97 of 115, full list 108 | simulated |
| 14 of those, the clearest names | 10,800 | 34 of 42, full list 37 | real sessions |

**The lesson:** asking a model to pick a skill from a list showed no loss at all. Only real sessions showed it. The full list costs about 2% of main-session spend here.

## 6. One-hour cache for subagents
Replay of the same 30 days with one lifetime for all requests of an agent:

| Agent | Cost with one hour against five minutes |
|---|---|
| implementer | -44% |
| ops-runner | -33% |
| flagship | +2% |
| security-auditor, breadth, blue-verify, green-team, red-team, researcher, searcher | +13% to +39% |

Only agents that wait for long commands gain. The vendor measured 20 to 25% saved on tasks with long commands. A script that keeps the cache warm would have saved about 1% of main-session cost at best, so we left it out.

## 7. Reply length
Four long agent reports, answered once with the built-in `Concise` style and once with a style whose length follows what the reader must decide.

| | Average words |
|---|---|
| Concise | 378 (353 to 392) |
| Brief | 190 (176 to 195) |

Three to four key terms per report were checked and present, but one dated follow-up and some numbers were dropped. One run each. It saves reading time; prose is about 1% of cost.

## 8. Tools that replace hand-written helpers
In 31 days agents had written 5,029 little HTML-to-text commands (about 1.1M output tokens) and 6,104 scripts to edit files (about 3.3M output tokens, 10% failed, 33% never checked that the text was there).

| Tool | Result |
|---|---|
| Page reader that prints only the matching passages | median 220 tokens a question against 5,726 for the whole page (20 pages); 199 of 200 facts found. An earlier 17 was only the matching line ([page reader tests](page-reader-tests.md)) |
| Many exact edits in one call | no before-and-after number: only the count above |

## 9. Compressors

| Tool | Result | Decision |
|---|---|---|
| SuperCompress (July 2026; 9,368 tokens, 9 facts, each with a wrong twin) | all 9 facts kept at every setting; 46 to 88% fewer tokens; but all 9 wrong twins were kept too, about 0.7 seconds a call, and JSON came back broken | not used |
| Caveman (short speech), single answers | bill -3% on Opus, about 0 on Sonnet; about a third of explanations lost a point | not used |

## Not tested
- The same session compacted early and late (the two recall groups are different sessions).
- Whether the plan limit counts cache reads. Our fit says little or nothing; that is likely, not proven.
