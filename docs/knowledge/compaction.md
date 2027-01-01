---
title: Compaction
topic: memory
summary: What a context compaction keeps and loses in Claude Code and Codex, what it costs, when it should run (autoCompactWindow), what to write down before it, and how to test your own setting.
when: Sessions pass 200K tokens, or /autocompact shows a window of 1M.
status: current
tested: 2026-12-22
evidence: docs/evidence/compaction-tests.md
applies_to: [claude-code, codex]
take: [docs/knowledge/compaction.md]
---
# Compaction

When a conversation gets too long, the tool replaces it with a summary. This page says what survives and when to let it happen.

## In short
- **Run `/autocompact` first.** It shows your window. On current 1M models the default `auto` is 400K and compacts near 367K. If that is what you see, leave it alone.
- Only if it shows a window of 1M, whatever stands behind it (also `1m tokens (default for this model)`), set `"autoCompactWindow": 500000` (a number) and remove `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`. In our replay that cut the cost of main sessions by 13.5% with idle compaction off, and by 5.9% with it on (the default). Subagents: 4.9%.
- Recall after one compaction was .91 for smaller contexts and .82 for very large ones. The interval of the difference includes zero, so read it as **no loss seen**.
- Rules survive. **Decisions and their reasons get lost**, above all after a second compaction. Write those down before.

## What we do and why
We went from compacting at about 735K tokens (1M window with a 75% override) to about 467K (window 500,000).

| Compacts at | Main sessions, cost (idle compaction off) | Subagents, cost | Note |
|---|---|---|---|
| 317K | +9.1% | -8.4% | long sessions compact again and again |
| 367K (vendor default) | -15.0% | -7.5% | some compactions left under 100K of room |
| **467K (ours)** | **-13.5%** (on: -5.9%) | **-4.9%** | always enough room |
| 735K (before) | 0 | 0 | |
| 967K | +9.7% | +1.3% | |

This is a replay of 30 days of one heavy user's logs, not a live test. From 367K to 517K the cost is nearly flat, so **do not move from `auto` to our number for the money**.
Our reason for 467K was room: our sessions grow very long and the text put back after a compaction grows with them. If that text grows twice as fast as we assumed, early compaction costs more, not less.

## How it works inside

**What happens.** A separate request sends the whole conversation with "summarise this". The answer replaces the history. Then the tool puts some things back.

| Thing | After compaction in Claude Code |
|---|---|
| System prompt, output style | unchanged |
| Project `CLAUDE.md`, rules without `paths:`, auto memory | read again from disk |
| Rules with `paths:`, a subfolder's `CLAUDE.md` | gone until a matching file is read again |
| The user's messages | put back word for word since 2.1.345 (our finding, not documented) |
| Skills you used | put back up to a limit, the start of the file first, the oldest dropped |
| Files that were read | paths of up to five recently changed files, not their text |
| Background commands and agents | keep running, with a reminder |
| Tool results, Claude's reasoning, long replies | only what the summary says |
| Output of `SessionStart` hooks that match `compact` | added |

All rows but the messages row are from the [vendor's table](https://code.claude.com/docs/en/context-window.md), read 2026-12-23. The messages row: 30 of 31 terminal compactions had the block; in headless tests it was missing in 3 of 6. Before 2.1.345 only 17% to 60% of those sentences survived.

**What is remembered** (questions from the log, answered from what was left):

| | Rules | Ids and numbers | Status | Decisions |
|---|---|---|---|---|
| After one compaction at about 735K | .90 | .86 | .80 | **.70** |
| After one at 200K to 541K | .91 | .96 | .89 | .86 |

After the next compaction the score was .67 over all; decisions after a second large one scored .27 (11 questions only). The two rows are different sessions, and many of the small ones were compacted while idle.

**What it costs.** Median 74 seconds. While the prompt cache is warm, the summary request reads the conversation from the cache, which is cheap. After a break the cache is gone and the whole conversation is paid again at the full input price.
The next request then writes a new cache: about 83,000 tokens in our sessions, most of it instructions, skills and restored text. So a compaction right after a pause is the most expensive kind; one between two tasks is the cheapest.

**Two different numbers.** The *window* is what you set. The *trigger* is about 33K lower: window 500,000 compacts near 467K, 400K near 367K.

**Settings in Claude Code**

| Setting | Effect |
|---|---|
| `/autocompact` | shows the window; `/autocompact 500k` saves one for the current model; `/autocompact auto` goes back |
| `"autoCompactWindow": 500000` | for all models, a number of at least 100000. A text such as `"500k"` was ignored without a warning on 2.1.354 |
| `CLAUDE_CODE_AUTO_COMPACT_WINDOW` | wins over the setting and the command |
| `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` | **remove it.** On 1M models it makes the default window 1M again, and it lowers the trigger inside any window |
| `autoCompactWindow: 200000` in an agent file | a smaller window for one subagent |
| `idleCompaction` | on by default: about an hour after the last message a conversation over 200K is compacted while the cache is still warm. Saves money on long pauses, costs detail. We have it off |

A window saved for Opus 5.5 does not carry over to 5.6.

## What to write down before it
Order by what gets lost first:
1. **Decisions and why**, including what was rejected.
2. **Where we are:** done, in progress, next step, what blocks.
3. **Exact values:** paths, branch, commit, ids, numbers, commands that worked.
4. **Measured results** and how to repeat them. Tool output does not survive.
5. The user's rules, word for word. They mostly survive one compaction, but a file is safe.

For work over several hours keep a `STATE.md` from the start and update it after each step. Then a compaction at a bad moment costs little. Bigger setups: [the save system](save-system.md).

Then compact **between two tasks**, with a focus: `/compact keep the open review findings and the commands that failed`.

## When it fits, when it does not
Pick the window like this:
1. **What comes back after a compaction?** Run `/context` right after one. In our sessions about 105K.
2. **Leave at least 100K to 200K of room** above that, or you compact all the time.
3. **How long are your sessions?** If they rarely pass 200K, none of this matters. `/clear` between tasks saves more.

| Model window | Advice |
|---|---|
| 200K | the trigger is near 167K. Do not lower it. Cut instructions, tools and skills instead; hand big reads to subagents |
| 1M model, `/autocompact` shows about 400K or less | leave it |
| `/autocompact` shows 1M, whatever stands behind it | 500K (the user decides) |
| Several million tokens in one session | a higher window, or better: split the work and start a new session from notes |
| Subagents | the same setting applies. For one that reads logs a smaller window is fine |

The row for 200K follows from the vendor's numbers and our rule of thumb; we tested 1M windows only.

## Take only this piece
1. **Look.** In a terminal: `claude -p "/autocompact"`. It names the window and where it comes from. In Git Bash put `MSYS_NO_PATHCONV=1` in front, or the slash turns into a path.
2. About 400K or less? **Stop here.** Any 1M, whatever stands behind it, also `1m tokens (default for this model)`, is not the good case: go on, if the user says yes.
3. Back up `~/.claude/settings.json`.
4. Set `"autoCompactWindow": 500000`. Remove `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` from `env`. Settings managed by your organisation win over yours; do not work around them.
5. **Check** in a new session: `claude -p "/autocompact"` says 500k and "settings".
6. **Undo:** put the old file back, or `/autocompact auto`.

## Test it yourself
1. **Watch a week.** Compactions are in the session logs (`~/.claude/projects/**/*.jsonl`) as `compact_boundary` with `preTokens`. Count them, and how full the context was right after.
2. **Recall test.** Take the log before one compaction. Let a model write ten questions with a quote as proof. Ask them right after, with "answer from what you know, no tools". Grade against the quotes.
3. **Read everything the model gets**, not only the summary text. We measured a big loss, built a hook, and then found that the messages were in another field of the same record.
4. **Compare the same session at two sizes** if you can. We did not, and that is the hole in our result.

## With GPT / Codex
Codex compacts too. In `~/.codex/config.toml` ([reference](https://learn.chatgpt.com/docs/config-file/config-reference.md), read 2026-12-23):

| Key | Effect |
|---|---|
| `model_auto_compact_token_limit` | number of tokens that starts compaction; unset uses the model's default |
| `model_auto_compact_token_limit_scope` | `total` (default) or `body_after_prefix`: count only what grew since the last compaction |
| `model_post_turn_compact_threshold_percent` | compacts after a finished answer when the context is this full; off when unset |
| `compact_prompt` | your own instruction for the summary |

Hooks for `PreCompact`, `PostCompact` and `SessionStart` with source `compact` [exist](https://learn.chatgpt.com/docs/hooks.md). We tested none of these keys: leave the limit unset, and use the list "what to write down" the same way.
A careful first step is `compact_prompt` with the five points above. In the ChatGPT and Claude apps you cannot set the point; start a new chat with a short summary instead.

## Tried and dropped
- **Compacting at 317K or below:** not proven better or worse on cost (the interval includes zero), with far more compactions. Not used.
- **A hook that puts the user's messages back:** printed nothing on 31 replayed compactions, because the tool already did it. It also runs before the new summary is on disk.
- **Keeping the cache warm with a ping:** saves little against its cost; not wired in.

## Known limits
- One heavy user, 1M windows, large instruction files. The cost numbers are modelled.
- The recall groups are different sessions. Only differences of ten points or more would have shown.
- Restoring the user's messages is not documented and can change with any version.

**Sources:** [our tests](../evidence/compaction-tests.md) · [model configuration](https://code.claude.com/docs/en/model-config.md) · [context window](https://code.claude.com/docs/en/context-window.md) · [prompt caching](https://code.claude.com/docs/en/prompt-caching.md) ·
[environment variables](https://code.claude.com/docs/en/env-vars.md) · [settings](https://code.claude.com/docs/en/settings-reference.md), read 2026-12-23
