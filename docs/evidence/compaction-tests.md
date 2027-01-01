---
title: Tests of context compaction, December 2026
topic: memory
summary: A 30-day replay of compaction thresholds, recall before and after real compactions, what Claude Code restores by version, and what a compaction costs.
status: current
tested: 2026-12-22
applies_to: [claude-code]
---
# Tests of compaction

The advice is in [compaction](../knowledge/compaction.md). Data: [`compaction-window-sweep.csv`](data/compaction-window-sweep.csv), [`compaction-recall.json`](data/compaction-recall.json).
Money is given as a percentage. Session text is private.

## 1. When to compact: a replay, not a live test
We replayed 30 days of request logs from one heavy user at different thresholds, at list price. Baseline: compaction at 735K tokens.

| Compacts at | Main sessions | Compactions a week | Subagents | Main, if restored text grows twice as fast |
|---|---|---|---|---|
| 267K | +56.8% | 355 | -9.3% | +537.5% |
| 317K | +9.1% | 150 | -8.4% | +409.8% |
| 367K | -15.0% | 53 | -7.5% | +311.1% |
| 417K | -15.1% | 36 | -6.3% | +218.1% |
| **467K (chosen)** | **-13.5%** | 29 | **-4.9%** | +113.9% |
| 567K | -8.2% | 20 | -3.3% | +41.9% |
| 735K | 0 | 11 | 0 | 0 |
| 967K | +9.7% | 7 | +1.3% | +7.6% |

- The interval for main sessions at 467K is about -19% to -9%.
- **The table has idle compaction off**, as we run it. It is on by default. The same replay with it on, against 735K with it on, gives
  -5.9% at 467K (-4.9% at 367K, -6.7% at 417K, -5.1% at 517K). The data file has both columns.
- At 317K and below, the intervals of the dearer rows include zero: not proven better or worse.
- From 367K to 517K the cost is nearly flat. At 367K ten compactions a week left under 100K tokens of room; at 467K none did.
- **What decides it:** the size right after a compaction. It starts near 90K here and grows with the session, because the user's messages are put back. We assumed 6% of the session's growth. The last
  column doubles that and adds heavy re-reading: then early compaction is a loss. The damage comes from a few sessions of several million tokens.
- **Limits.** Modelled from logs. One user, 1M windows, large instruction files.

## 2. What is remembered
Questions were written from the log before a real compaction, then answered from only what the model had afterwards, without tools. Reader and grader: Sonnet 5.6.

| Compacted at | Score | Interval | Questions, sessions | Rules | Decisions | Ids | Status |
|---|---|---|---|---|---|---|---|
| About 735K | .82 | .74 to .91 | 124, 8 | .90 | .70 | .86 | .80 |
| 200K to 541K | .91 | .86 to .97 | 84, 13 | .91 | .86 | .96 | .89 |
| After the next compaction, pooled | .67 | wide | 90, 8 | | | | |

- The difference between the first two rows is -.02 to +.19: **no loss seen**, not a proven gain.
- **The caveat:** the rows are different sessions, and many of the small ones were compacted while idle. The same session was never compacted at both sizes.
- After a second large compaction decisions scored .27 (11 questions, 3 sessions). Rules the user stated held at .85 or more.
- In the 30 requests after a compaction we saw no clear rise in repeated reads, repeated commands or repeated errors. Most of that data is from versions before 2.1.345.

## 3. What Claude Code puts back, by version
Share of the user's own sentences still there word for word, 128 terminal compactions (two small rows are only in the data file):

| Version | Compactions | In the summary | In everything the model gets |
|---|---|---|---|
| 2.1.322 | 9 | 17% | 17% |
| 2.1.323 | 7 | 58% | 60% |
| 2.1.326 | 19 | 22% | 22% |
| 2.1.330 | 9 | 27% | 27% |
| 2.1.332 | 48 | 58% | 58% |
| **2.1.345** | 23 | 66% | **100%** |
| **2.1.352** | 4 | 87% | **100%** |
| **2.1.354** | 4 | 48% | **100%** |

- Since 2.1.345 a field `earlierMessages` on the summary record holds the user's messages. It was there in 30 of 31 terminal compactions; the 31st lost nothing. In small headless tests it was missing in 3 of 6.
- We found no changelog entry, so it can change.
- **What was wrong:** our first measurement read only the summary text, and we built a hook against a loss that no longer existed.

## 4. What a compaction costs
100 main-session compactions: median 74 s. The next request carries about 105K tokens, of which about 28K come from the cache and 83K are written again. The summary is about 17,000 characters.

## 5. Settings, checked on 2.1.354
- After the override was removed, our own PC still reported a 1M window, not the documented 400K.
- `autoCompactWindow: 500000` gave an effective window of 480,000 in a main session and in a subagent. The trigger is the window minus about 33K. We did not fill a session that far.
- With a 100K window real sessions compacted at about 73K, and at about 60K with `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=75`.
- A text value such as `"100k"` in the settings file was ignored without a warning.
