---
title: Tests behind every speedup
topic: speed
summary: Before and after, sample, proof of equal results and doubts for each speedup of hooks, tests, searches, saves and Rust ports, and for the ideas that failed.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Speed tests

The method and the advice are in [speed](../knowledge/speed.md). All rows are in [`data/speed-tests.csv`](data/speed-tests.csv). One Windows 11 laptop with
virus scanning on, unless a row says otherwise. Rust has its own page: [Rust port tests](rust-port-tests.md).

## 1. Where the time goes in a week (2026-12-22)
From hook telemetry of three days and one week of session files of a heavy user.

| Wait | Size | What we did |
|---|---|---|
| Shell commands, all | 158 hours, many of them in parallel agents | split further, below |
| of these: polling for real jobs | 70 hours | nothing: the loops overshoot by about 1 hour a week |
| Slow commands run one after another | 23.6 hours | at most 13 could be saved; web searches now run together |
| Waiting for checks on GitHub | 14.5 hours | not touched |
| All hooks | about 2 percent of the shell time | only the prompt hook, because a person waits for it |

**Doubt.** Hours of parallel agents add up to more than the clock. They show the share, not what a person waited.

## 2. The prompt hook (2026-12-22)
- **Question.** Why does the first word take so long after Enter?
- **Set-up.** Telemetry of 621 prompts: 1,874 ms median from Enter to the first token, 658 ms of it in prompt hooks. One hook of a security plugin made a git
  snapshot of the work tree on every prompt.
- **Change.** `"async": true` on that hook. The snapshot is only read later, so nothing has to wait for it.
- **Result.** 693 ms (126 prompts) to 73 ms (68 prompts), medians.
- **Doubt.** Before and after are different sessions, and the later ones may be mostly automated. In a very fast turn the plugin could read a late snapshot.

## 3. The guard's test suite (2026-12-22)
- **Set-up.** 3,378 cases. Each used to start the hook as its own process.
- **Change.** Compile the hook once and run each case in a fresh copy inside the test process. Cases about time-outs, hangs and crashes still start a real process.
- **Result.** 481 s to 92 s. All 3,378 output lines equal. Three bugs planted in the guard were caught (3 to 5 failures each), and old and new mode agreed on 163 of 163 cases for each broken guard.

## 4. The health check of the notes (2026-12-22)
| Part | Before | After | How |
|---|---|---|---|
| Is every note in the text index? | 107 s | 0.1 s | one pass over the table instead of one query per note |
| Heads of 1,500 new files | 6.8 s | 0.47 s | 16 reader threads: the first opening of a file waits about 4.6 ms for the virus scan |
| 20 test scripts | 45 s | 12 s | four at a time |
| Whole check | 159 s | 27 s | all three |

A second reviewer then compared old and new on 3,000 made-up fixtures and found the same results, plus one hidden weakness: a column name without its table
would bind to the wrong table after a schema change. Fixed.

## 5. Notes search (2026-09-26 to 2026-12-22)
| Date | Change | Median | 95th percentile | Quality |
|---|---|---|---|---|
| 09-26 | common words dropped, one hit per note | 85 to 34 ms | not kept | right note in the first five: 0.74 to 0.80 |
| 10-01 | no fallback to embeddings | 218 to 51 ms | 3.1 s to 68 ms | 0.91 both ways; the embedding server had held 3.4 GB of memory |
| 12-22 | rank first, then fetch the text of the best rows | 259 to 178 ms | 366 to 224 ms | 434 recorded commands gave equal output, warnings and exit codes |

The medians of different dates are not one series: the index and the output grew in between. On 12-22 the calls were paired, 180 on a quiet PC, and old against old
differed by 1 ms. The slow part was `ORDER BY bm25(...) LIMIT n` in SQLite's text search with wide columns: it reads the full text of every match. Sorting
`(score, rowid)` first took that stage from 97 to 53 ms.

## 6. Guard start-up and worst case
- **Cached bytecode (2026-11-28).** Python never caches the script it is started with, and compiling this one cost 18 ms per call. A small launcher runs it from its own cache, which
  carries the hash of the source. 561 recorded calls: median 71 to 50 ms, sum 42.5 to 30.6 s, all answers equal. The first replay showed 3 differences; they came from
  "show this note once" markers shared between runs, so each run now gets its own state folder.
- **Worst case (2026-12-19).** The 95th percentile was fine (about 10 ms inside the process), but the slowest of 77,493 recorded calls took 1,076 ms. Two pure helpers were asked the same
  question again and again. Remembering their answers inside one call brought it to 303 ms, with 0 changed decisions. On made-up long commands a pattern went from 51.6 s to 0.1 s.
- **Fewer processes (2026-10-19).** Hooks written as `command` plus `args` start the program directly. Before, each hook cost four processes and a console host.

## 7. Session save, status, web search (2026-12-22)
- **Save.** The index and the backup push at the end of a save took 8.6 to 9.2 s; in the background the person waits 0.3 s. Measured on a copy with a simulated index run. The first version hid
  failures: a second reviewer found six defects, so the background job now writes a status that the next session reads out.
- **Status.** Eight commands one after another took 33 s and printed 6 KB for the model to judge. One script runs them at once in 6 s, and the failure rules are code. A probe that does not
  answer is a red line.
- **Web search.** Four searches at once: 1.0 to 3.7 s instead of 6.6 s. **Our first number, "three times faster", was false:** one engine was on a cool-down and had
  returned four empty answers. Count the results before you believe a speedup.

## 8. The replay harness (2026-10-19)
A replay of 133,898 recorded calls took about 7 hours, almost all of it in one shell syntax check per call. That check was replaced by a stub, and only the 7,378 calls whose input to
it had changed were checked for real: about 6 minutes, 0 quote verdicts changed. While doing this we found that the old harness had remembered the first syntax answer and returned it for
**all** calls. Every earlier replay had never tested quotes.

## 9. Tried and dropped
| Idea | Why not |
|---|---|
| A permanent hook server | hooks are about 2 percent of the wait, and a server that is down lets every call through or blocks all |
| Remembering compiled patterns in the guard | 30 ms a call, in the file where a mistake costs most |
| A shorter skill list in the main session | the first answer came no sooner, and real sessions loaded the right skill in 57 of 80 cases instead of 69 (p = 0.004) |
| Ending a browser wait when the page "looks quiet" | up to 75 percent of a page's text was lost |
| A Rust port of the hooks | about 85,000 calls a month times 0.11 s is 2.6 hours against 279 hours of shell time |
| A Rust port of the notes search | 849 searches a month times 0.66 s is 9 minutes |
