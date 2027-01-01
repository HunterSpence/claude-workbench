---
title: Digest, models and tokens
domain: _shared
status: active
---
# Models and tokens: which model, which effort, and what makes a session expensive

Read this before choosing a model or an effort level for a task or a subagent, before a long or parallel run, and when
the seat's usage runs out early. The full articles, with the tests, are in the kit: `docs/knowledge/models-and-effort.md`,
`docs/knowledge/token-savings.md`, `docs/knowledge/web-search-and-research.md`. Kit paths sit under `<WB>/kit/` (`<WB>` is the
`workbench` folder in your Claude configuration folder).

## Which model
- **Opus 5.6 `high`** for hard builds, final documents, research reports, operations, security and final checks.
  **Sonnet 5.6 `high`** for planned code, collecting and attacking a plan. **Opus 5.6 `low`** for web search, or Sonnet 5.6
  `high` where Opus 5.6 is not allowed. **Haiku 5.5 `high`** only for reading text that is handed over.
- **Unsure?** Take the more careful row. Sonnet at `high` is not enough: go to Opus at `low`, not to Sonnet at `xhigh`.
- **The live table with its evidence is `docs/model-routing.md`** (generated). Link it; never copy it into a note.
- **Agent files name the alias** (`opus`, `sonnet`, `haiku`). When the company blocks the newest version, an alias becomes the
  newest allowed one of its family [S4]. A blocked full id gets no such swap [S1].
- **On a company plan:** Enterprise starts on Opus 5.5 until the organisation allows 5.6 [S4]; Opus 5.6 needs 30-day data
  retention [S7]. Both 5.6 models need Claude Code 2.1.354 or later [S4]. Never work around a block.
- **The small model never** gets facts from memory, tool loops, code, operations, security, regulated work, final documents or
  gates, and never runs at `xhigh` or `max`.

## Effort
- **Stop at `high`.** On Opus 5.6 `xhigh` costs about 1.5 times `high` for under one point, and `max` about 3.5 times `xhigh`
  (averages of published benchmarks) [M1]. Usage limit tight: `medium` on Opus 5.6 is the first place to save.
- **How Claude Code resolves the session level:** `CLAUDE_CODE_EFFORT_LEVEL`, then `/effort`, then `--effort`, then the saved
  level per model, then the model's default, `medium` on all current models [S4]. A subagent's or skill's `effort` line
  overrides the session level but not the environment variable [S4].
- **So never set `CLAUDE_CODE_EFFORT_LEVEL`:** it flattens every agent to one level. Give every agent file an `effort:` line.
- `/effort` confirmed with Enter changes the default of every new session; `s` changes only this one [S4].

## Which model a subagent runs on
- **Order:** the per-call `model` parameter, then the subagent's `model` frontmatter, then `CLAUDE_CODE_SUBAGENT_MODEL`,
  then the main conversation's model [S1]. Before Claude Code v2.1.251 the variable came first [S1].
- **Never set `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`:** it forces one model onto every subagent [S1].
- **Check, do not assume:** `tools/lane-cost/lane_cost.py --last 1` prints the model a subagent really ran on.

## Fallback
- **A fallback silently changes who produced a verdict.** Gate agents open each verdict with `Model: <id>` (kit rule).
- Not available: a chain of at most three models, for the current turn only; entries the company's list excludes are dropped
  [S4].
- Flagged by a safety filter: the session moves to an older model and stays there until `/model` [S4]. With
  `switchModelsOnFlag` set to `false` a subagent fails instead [S4].

## What makes a session expensive
- **Context size.** Cache reads and writes were most of the cost in our logs, the text written to you about one percent [M2].
- **Biggest levers, in order:** model and effort; compaction before the window is nearly full; agents without the skill list
  and, for searchers, without the rules files; ponytail for build work ([[_shared/digests/ponytail-measurements]]); no long
  idle gaps.
- **Keep the full skill list in the main session.** Names only lost about one correct skill start in six [M3]. Past its budget
  of 1% of the window Claude Code drops the descriptions of the least used skills [S6].
- **Habits:** `/clear` between unrelated tasks, `/compact` with what to keep, long reading in a subagent.
- **Batch API** for work nobody waits on: 50% of the standard price [S5]. **Agent teams** use about 7x more tokens when
  teammates run in plan mode [S3]. A command-line tool adds no per-tool listing, an MCP server does [S3].

## Prompt cache
- **Breakers:** switching model, changing the loaded tool definitions, compaction, a pause longer than the lifetime [S2].
- **Keepers:** permission mode, loading a skill, starting a subagent; editing CLAUDE.md, which applies only after `/clear`,
  `/compact` or a restart [S2].
- **Does an effort switch halfway through a session throw away the prompt cache?** Not on the current models with an API key or
  a Claude subscription [S2]. It does on Bedrock, Google Cloud or a gateway, and on older models [S2].
- **Lifetime:** one hour for the main conversation on a subscription within plan usage, five minutes otherwise and for
  subagents [S2]. `subagentPromptCacheTtl` in settings overrides the lifetime in every agent file [S2]. One hour pays only
  for agents that wait on long commands.
- **See it:** `/usage` shows hit ratio, misses and the likely cause [S2].

## Measurements
- [M1] Cost ratio and score difference per effort step, published points only · corpus eight public benchmarks with cost and score per level · n=five levels on two models · tier R1
- [M2] Real request logs priced at list prices, main sessions and subagents · corpus one heavy user's month · n=tens of thousands of requests · tier R0
- [M3] Skill list with names only against the full list, counted by the skill that really loaded · corpus real requests replayed in real sessions · n=eighty requests · tier R0

## Sources
- [S1] Claude Code docs, Create custom subagents · https://code.claude.com/docs/en/sub-agents · fetched 2026-12-23
- [S2] Claude Code docs, How Claude Code uses prompt caching · https://code.claude.com/docs/en/prompt-caching · fetched 2026-12-23
- [S3] Claude Code docs, Manage costs effectively · https://code.claude.com/docs/en/costs · fetched 2026-12-23
- [S4] Claude Code docs, Model configuration · https://code.claude.com/docs/en/model-config · fetched 2026-12-22
- [S5] Claude API docs, Pricing · https://platform.claude.com/docs/en/about-claude/pricing · fetched 2026-12-23
- [S6] Claude Code docs, Extend Claude with skills · https://code.claude.com/docs/en/skills · fetched 2026-12-23
- [S7] Claude API docs, What's new in Claude Opus 5.6 · https://platform.claude.com/docs/en/models/opus-5-6/whats-new-opus-5-6 · fetched 2026-12-22
