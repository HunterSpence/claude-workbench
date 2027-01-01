---
title: Token savings
topic: tokens
summary: Every way we found to cut the tokens and cost of Claude Code or Codex, ranked by measured gain, with settings, prompt cache rules, skill list budget, tools we rejected and how to measure your own.
when: You hit usage limits or pay per token. Short sessions gain little.
status: current
tested: 2026-12-23
evidence: docs/evidence/token-tests.md
applies_to: [claude-code, codex]
take: [tools/token-split, tools/lane-cost, extras/output-styles/brief.md]
---
# Token savings

## In short
- **Context size is the big lever.** In our logs reading and writing the cache was 69 to 81% of the cost. The text the model writes to you was about 1%.
- Biggest gains, in this order: the right model at the right effort, compact earlier, agents that load only what they need, ponytail for code, no long idle gaps.
- **Keep the full skill list in your main session.** Shortening it looked free in a simple test and lost 12 of 69 correct skill starts in real sessions.
- Measure before and after. Two of our "savings" were a test that had silently not run.

## What we do and why
Ranked by gain. Shares come from one heavy setup with 1M-token windows; yours will differ.

| # | What we do | Before, after | Gain | How sure |
|---|---|---|---|---|
| 1 | Stop at effort `high`; `low` for search ([models and effort](models-and-effort.md)) | `xhigh` to `high` on Opus 5.6 | a third less, under 1 point lost | eight published benchmarks |
| 2 | Build agents carry the ponytail rules and a code map ([ponytail](ponytail.md)) | $0.380 to $0.288 a ticket on Opus 5.6 | 24 to 27% of small coding jobs | 12 tickets, 90% interval 16 to 36% |
| 3 | Compact at about 467K tokens, not 735K ([compaction](compaction.md)) | replay of 30 days | main sessions -13.5% with idle compaction off, -5.9% with it on (default); subagents -4.9% | modelled. **Only if your window is 1M.** The default (`auto`) already compacts near 367K: leave it |
| 4 | Search agent without the rules files | first request 30,002 to 11,737 tokens | 61% of its starting context | size measured, quality on one question |
| 5 | Skill list off in agents that never use one | request 44,180 to 29,105 tokens | 34% of each request | 9 of 774 runs had used a skill |
| 6 | No idle gaps: finish, save, start fresh | main session idle over an hour: 3.7% of all cost; subagent woken after five minutes: 2.4% | up to 6% | from logs |
| 7 | A page reader that prints only matching passages | 5,726 to 220 tokens for one question (median) | large per lookup | 20 pages, 199 of 200 facts found |
| 8 | One-hour cache only for agents that wait on long commands | replay | -44% and -33% for two agents; +2 to +39% for all others | modelled |
| 9 | PowerShell tool off where Bash does the work | | 3,700 tokens a request | measured size |
| 10 | Short reply style | 378 to 190 words | reading time; about 1% of cost | four reports |

## How it works inside

### What a session costs before your first word
60,300 tokens in our main session: rules and memory 17,300, built-in tools 16,100, skills 13,100, start messages 6,900, MCP instructions 2,300, system prompt 2,200, agents 1,700, loaded MCP tools 700. Another 49,900 tokens of tools wait to be found on demand. Every request pays for this again at the cache-read rate, a twentieth of the input price on Opus and Sonnet.

So: a short `CLAUDE.md`, tool search on (the default; do not set `ENABLE_TOOL_SEARCH=false`), unused MCP servers off, and a command-line tool (`gh`, `aws`) instead of an MCP server when both exist.

### Agents that load less
In the head of the agent file:
```yaml
disallowedTools: [Agent, Skill, Write, Edit, NotebookEdit]   # Skill: the skill list is gone from every request
omitClaudeMd: true                                          # no user, project and local CLAUDE.md or rules; Claude Code 2.1.271+
```
- **Add `Skill` to the list that is there. Never replace the list:** the other entries are the write protection.
- Keep the skill list for agents that build or plan. An agent without it can still read a skill's `SKILL.md` when you name it.
- Before `omitClaudeMd`, copy the rules that bind that agent (what it may send, open or change) into its own file. Managed company rules still load. It has no effect when the agent runs as the main session.

### Prompt cache
The API reads an unchanged start of the conversation from the cache. The match is exact from the first token.

| Breaks the cache | Keeps it |
|---|---|
| switching the model, also by a fallback | editing `CLAUDE.md` (it applies after `/clear`, `/compact` or a restart) |
| connecting or removing an MCP server when its tools load at the start | the same with tool search on |
| compaction, by design | changing the permission mode, loading a skill, `/rewind` |
| a pause longer than the cache lives | starting a subagent (it has a cache of its own) |
| an update of Claude Code, fast mode on, many images | changing effort, on current models with an API key or a Claude subscription |

An effort change does break it on Bedrock, Google Cloud and gateways, and in your own API code when you change the top-level value.

**How long it lives.** Main conversation: one hour on a subscription inside its limits, five minutes with an API key, a cloud provider or usage credits. Everything else: five minutes. Writing for one hour costs twice the input price, for five minutes 1.25 times, so an hour pays only with real pauses. First match wins: `FORCE_PROMPT_CACHING_5M=1`, the environment variable of the bucket, `promptCacheTtl` or `subagentPromptCacheTtl`, the agent's `experimental: cacheTtl`, `ENABLE_PROMPT_CACHING_1H=1`, the default. **So `subagentPromptCacheTtl` in settings silently overrules every agent file.**

### The skill list
- Claude Code gives it 1% of the window (`skillListingBudgetFraction`, default `0.01`) and cuts each skill's text at 1,536 characters.
- **Over budget it drops descriptions, not names,** of the least used skills, without telling you. A skill without a description is hardly ever started. We set `0.02`; it is a ceiling, not a cost.
- `/doctor` estimates the size, `/context` shows it after the cut.
- `skillOverrides` (`on`, `name-only`, `user-invocable-only`, `off`) works on your own and project skills, never on plugin skills. For those use `/plugin`, or `disable-model-invocation: true` in the skill itself: right for skills that only a person types.
- After a change, count real starts: `py -3 <KIT>/tools/skill-probe/skill_probe.py --kit`.

### Will a cheaper model save money?
Compare per kind of token. Haiku 5.5 against Sonnet 5.6: 20 times cheaper for input, output and cache writes up to 100K tokens of prompt, 10 times for cache reads. Over 100K tokens only 4 and 2 times. Agent sessions have long prompts and spend mostly on the cache, so count with 2 to 4. Sonnet costs half of Opus everywhere, but took 128 turns where Opus needed 33 and ended up dearer on search.

## When it fits, when it does not
- **Short sessions on a 200K window:** items 3 and 6 bring nothing. Start with 1, 2 and 5.
- **A company plan may count differently from list prices.** Our logs suggest that cache reads count little toward a plan's weekly limit; that is likely, not proven.
- **Do not save on** checks, tests, or the reading a decision needs.

Habits that cost nothing: `/clear` between unrelated tasks. `/compact <what to keep>` at a natural break. Hand searching and long reading to an agent, so only the answer comes back. Send a follow-up to an agent within five minutes, or start a new one.

## Take only this piece
1. **Measure first:**
   ```
   py -3 <KIT>/tools/token-split/token_split.py --days 14
   py -3 <KIT>/tools/token-split/token_split.py startup
   ```
   The first shows cost by kind of token, the second what your setup adds before you type. In Claude Code: `/usage`, `/context`.
2. **Look** at `disallowedTools` in your agent files and at your window: `claude -p "/autocompact"` (in Git Bash put `MSYS_NO_PATHCONV=1` in front).
3. **Back up** the files you change (`.bak-tokens`).
4. **Change one thing,** start a new session, and check that it arrived. For the skill list: run the agent once and compare the first request's tokens in its transcript.
5. **Compare a normal week with a normal week.** Same kind of work, or the number means nothing.
6. **Undo:** copy the backup back, new session.

**Short reply style:** copy `extras/output-styles/brief.md` to `%USERPROFILE%\.claude\output-styles\`, set `"outputStyle": "Brief"`, restart.

## With GPT / Codex
- Same principle: the size of the context decides. Cached input is 20 times cheaper on Astra, Sol and Terra, 10 times on Luna. A prompt over 272K tokens doubles the input price for the whole request.
- `config.toml`: `model_auto_compact_token_limit` (when to compact), `tool_output_token_limit` (how much of a tool result is kept), `model_reasoning_effort`.
- **Codex lists skills by name and path only** (CLI 0.176.0 and later), so its skill list is small already, but a skill is found by its name. Name it after the task, or set `omit_skill_descriptions = false` under `[features]`. The list may use 2% of the context.
- `AGENTS.md` is read up to 32 KiB by default. The ponytail and agent advice carries over in principle; **we measured none of it in Codex.**

## Tried and dropped

| Tried | Result | Why dropped |
|---|---|---|
| Skill list as names only, main session | right skill in 57 of 80 real requests, not 69 | p = 0.004 |
| Compact at 317K or lower | not proven better or worse on cost; it compacts again and again | [compaction tests](../evidence/compaction-tests.md) |
| Keep-warm script for the cache | at best about 1% of main-session cost | one more part to break |
| One hour of cache for all agents | seven of ten got 13 to 39% dearer | set it per agent |
| Caveman (short speech) | -3% on Opus, nothing on Sonnet; a third of explanations lost a point | quality |
| SuperCompress | 46 to 88% fewer tokens, but kept every wrong twin, broke JSON, 0.7 s a call | quality and speed |
| Proxies that compress requests on their way to the model | not measured | every request passes third-party code, some send usage data unless told not to |
| context-mode | not measured | Elastic License 2.0: ask your legal team first |
| `claude-token-efficient` settings file | not run | adds a hook that commits with `--no-verify` |
| A model switch between planning and building (`opusplan`) | not measured | each switch rebuilds the cache |

Licence and hook claims were checked in October 2026; check again before you use one.

## Known limits
- One user, one machine, November and December 2026. Items 3 and 8 are replays of logs, not live tests.
- We did not test the slim agents on long jobs.
- Gains overlap. Do not add them up.

## Sources
Read 2026-12-23: [prompt caching in Claude Code](https://code.claude.com/docs/en/prompt-caching), [skills](https://code.claude.com/docs/en/skills), [subagents](https://code.claude.com/docs/en/sub-agents), [costs](https://code.claude.com/docs/en/costs), [prices](https://platform.claude.com/docs/en/about-claude/pricing), [Codex configuration](https://learn.chatgpt.com/docs/config-file/config-reference), [Codex skills](https://learn.chatgpt.com/docs/build-skills), [OpenAI prices](https://developers.openai.com/api/docs/pricing). Tests: [token tests](../evidence/token-tests.md).
