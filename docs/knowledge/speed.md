---
title: Make a slow thing fast, with proof
topic: speed
summary: How to speed up hooks, scripts, tests, searches and agent work - split the wall clock, fix the biggest share, prove equal results - with every speedup we measured, what we rejected, and when a Rust port pays.
when: A person waits for it several times a day. Not for waits on a model or a server.
status: current
tested: 2026-12-22
evidence: docs/evidence/speed-tests.md
applies_to: [claude-code, codex]
take: [extras/skills/speed-audit/SKILL.md, extras/skills/rust-port]
---
# Make a slow thing fast, with proof

## In short
- **Measure before you change anything.** Split the wait into model, network, disk, process starts and own code. Then fix only the biggest part.
- Most of our gains came from **stopping useless work**: one query instead of 1,500, no second process, no waiting for something nobody needs yet. New languages came last.
- A speedup counts only when the **answers are the same** on real recorded inputs and the gain is bigger than the noise between two runs of the old code.
- Most waits in agent work are the model, the network and real jobs. No clever code changes those.
- Rust pays for heavy pure calculation on the live path, and for nothing else we tried.

## What we do and why: the method
| Step | Do | Leave behind |
|---|---|---|
| 1. Name the wait | Which wait does a person feel, on which real input? Was it ever fast, and what changed? | one frozen workload |
| 2. Noise | Run the old code three times or more | median, 90th percentile, spread |
| 3. Split | Wall time by part. Skip every part under 2 percent | a ranked table |
| 4. Cheapest lever | In this order: same code started faster; stop repeating work; fewer or parallel round trips; smaller model or lower effort for the step; better algorithm; compile the hot function | one change |
| 5. Prove | Replay recorded inputs through old and new in separate processes. Compare output, errors and exit code. Plant one bug: the check must fail | "N of N equal, planted bug caught" |
| 6. Measure again | Same workload, same number of runs | before and after beside the noise |
| 7. Undo and budget | One line to go back. Write the number down where the next person changes the code | a limit that a regression breaks |

**How to split.** Python: `python -X importtime`, `cProfile`, `py-spy record --idle`. Node: `--cpu-prof`. Start of a process: time an empty script beside the real call. Agent sessions: the time stamps in the session files, or
Claude Code's own telemetry if the company allows it.

## Every speedup, in one table
"Copy" says what a reader can take. Details, samples and doubts of each row: [speed tests](../evidence/speed-tests.md).

| What | Before | After | How | Proof | Copy |
|---|---|---|---|---|---|
| Hook that looked for Python | 60.2 s | 0.87 s | the Windows Store alias for `python3.13` never answers; switch the aliases off, only if another Python is installed (`py -0p` shows one) | a script that does nothing also took 60.2 s | Settings, Apps, Advanced app settings, App execution aliases: off for Python, after `py -0p` showed another one |
| Prompt hook of a plugin | 693 ms | 73 ms | `"async": true`, because its result is only read later | live telemetry | time every `UserPromptSubmit` hook; make the ones async that cannot block |
| Hooks in general | 4 processes each | 1 | `command` plus `args` starts the program without a shell | process trace | write hooks in that form |
| Guard, usual call | 71 ms | 50 ms | run it from cached bytecode; Python never caches the start script | 561 of 561 equal | launcher idea below |
| Guard, worst call | 1,076 ms | 303 ms | remember the answers of two helpers inside one call | 77,493 calls, 0 changed | look at the slowest call, not only the average |
| Hook that walked the home folder | 3.2 s | 0.14 s | skip the search when the folder is the home folder or a drive root | hook tests | same check in every hook that searches files |
| Guard test suite | 481 s | 92 s | run cases inside one process; start real processes only for time-outs and crashes | 3,378 of 3,378 lines, 3 planted bugs | same idea for any suite that starts a script per case |
| Replay of recorded calls | 7 h | 6 min | stub the one slow check, test that part alone | same verdicts | find the single call that eats the time |
| Health check of the notes | 159 s | 27 s | the next three rows | same report | |
| - one query in it | 107 s | 0.1 s | one pass over the table, not one query per note | same counts | look for a query inside a loop |
| - first read of 1,500 files | 6.8 s | 0.47 s | 16 reader threads; each first opening waits for the virus scan | same bytes | `ThreadPoolExecutor(16)` around `read_bytes` |
| - 20 test scripts | 45 s | 12 s | four at a time | every exit code equal | only for tests that share no file |
| Setup status | 33 s | 6 s | eight commands at once in one script; rules in code | tests | [`stack_status.py`](assets/stack_status.py) |
| Notes search | 259 ms | 178 ms | rank `(score, rowid)` first, fetch the text of the winners after | 434 commands equal | any SQLite text search with long columns |
| Notes search, older | 85 ms | 34 ms | drop common words, one hit per note | quality went up, 0.74 to 0.80 | |
| Notes search without embeddings | 3.1 s (p95) | 68 ms (p95) | the fallback model answered nothing better | 0.91 both ways | test the fallback, then remove it |
| Notes search app, plain query | 5.3 s | 2.4 s | skip the start-up of the big program | 509 of 509 equal | keep a process warm, or read the store directly |
| Notes search app, exact query | 4.3 s | 75 ms | read the database file directly | same 509 | |
| Text index rebuild | 7.7 s | 3.1 s | no embedding models loaded | same index | |
| Embedding on the CPU | 1 | 0.30 to 0.48 | 2 threads instead of all; too many threads fight | same results | set the thread count, then measure |
| End of a session save | 8.6 to 9.2 s | 0.3 s | index and push in the background; the next session reports a failure | same end state | needs a status record, see below |
| Four web searches | 6.6 s | 1.0 to 3.7 s | at the same time | results counted | |
| Archive scan | 7.06 s | 6.45 s | read each file once, keep small ones in memory | 92 of 92 reports | |
| Language detector (Rust) | 31.0 s | 18.7 s | port of one hot function | output identical | `rust-port` skill |
| String validator (Rust) | 1.43 s | 0.18 s | same | 3,045 of 3,045 held out | same |
| Tokenizer (Rust) | 5.82 s | 2.62 s | same; not used, see below | 274 of 274 | same |

Savings in tokens rather than time (earlier compaction, no skill list in agents, a reader that returns only matching passages) are in the articles of the topic *tokens*.

## How it works inside: four patterns worth copying
**1. Fetch late in SQLite text search.** `order by bm25(t) limit 10` with the text column in the select list reads the text of every match.
```sql
with top as (select rowid, bm25(notes) as score from notes where notes match ? order by score, rowid limit 10)
select n.title, n.body, top.score from top join notes n on n.rowid = top.rowid order by top.score, top.rowid;
```
**2. Parallel first reads.** The virus scanner checks a file when it is opened for the first time, about 5 ms each here. The scans run side by side.
```python
with ThreadPoolExecutor(16) as ex:
    data = dict(zip(paths, ex.map(Path.read_bytes, paths)))
```
**3. A cached start.** The launcher reads the script, takes `importlib.util.source_hash(source)`, and runs the stored code object when the hash matches; otherwise it compiles and stores it again. The hash
only recognises an **old** cache. Whoever can write files can also write a false cache with the right hash. So for a hook that protects something: refuse writes to the cache file, and compile again and compare at session
start. For anything else skip this trick; it saves 20 ms.

**4. Background work that cannot fail in silence.** The foreground does the checks and the part a person needs. The background job writes one record: finished, or the reason why not. The next session
shows the record until a good run replaces it. Without that record you have traded nine seconds for a backup that may have stopped weeks ago.

## When it fits, when it does not
| Situation | Do |
|---|---|
| A person waits for it several times a day | the whole method |
| It runs at night | leave it, unless it hits its time limit |
| The wait is a model answer | lower the effort or use a smaller model for that step; ask for less output; run independent calls at once |
| The wait is a job on a server | start other work; a faster polling loop saves nothing (ours overshot by 1 hour in 70) |
| It only starts slowly | a warm process, fewer imports, or no process at all |
| The code guards something | speed is second; prove 0 lost refusals first ([hooks and guards](hooks-and-guards.md)) |

### When Rust pays, and when it does not
| The wait is | Rust? | Evidence |
|---|---|---|
| Pure calculation, 20 percent or more of the run, small inputs and results, **on the live path** | yes | validator 8.0 times faster, language detector 1.65 times in the real tool |
| A function that returns a huge list to Python or JavaScript | move the cut outward, or no | tokenizer with 900,000 results: per call 1.6 times **slower** through one tool, 4.4 times faster through another |
| A fully tested port that the live program never calls | no | a syntax checker 17 times faster, not shipped: a C library answers first |
| Start of a program, files, database, network, model | no | search app: 5.3 s to 2.4 s in Python, by skipping the start |
| Quality of a search or a graph | no | speed was not the problem |
| Many short calls of a cheap hook | no | 2.6 hours against 279 hours of shell time a month |

Two tools do the port: `rust-anything` for whole classes, `fast-anything` for small functions called often. Neither tool's own check is enough: planted bugs were missed 12 of 12 and 10 of 12 times by their
own recordings. The `rust-port` skill adds whole-run samples, a held-out set and a mutation score. All numbers: [Rust port tests](../evidence/rust-port-tests.md).

## Take only this piece
1. **See what is there.** `/hooks` lists your hooks with their source. Note which ones run on `UserPromptSubmit` and `PreToolUse`.
2. **Time them.** In PowerShell: `Measure-Command { Get-Content sample.json | <hook command> }`, three times. `sample.json` is one event as the hooks reference shows it.
3. **Pick one.** Over 200 ms on every prompt or every tool call is worth an hour. Everything else is not.
4. **Back up** the settings file or the script: `Copy-Item settings.json settings.json.bak-speed`.
5. **Change one thing** from the table.
6. **Check.** Time it again, three times, and replay a few real inputs through both versions. Expected: the gain is bigger than the spread of the old runs, and `git diff --no-index old.txt new.txt` prints nothing.
7. **Undo:** put the backup back. Hook settings load at session start, so open a new session.

For a bigger job copy the skill folder `extras/skills/speed-audit` to `~/.claude/skills/` and ask "why is X slow".

## With GPT / Codex
The method is the same. Codex has its own hooks and settings, so rows about `async` hooks and `/hooks` do not carry over; everything about scripts, SQLite, files and Rust does. Put the method table into a skill or `AGENTS.md`.

## Tried and dropped
| Idea | Result | Why it went |
|---|---|---|
| One permanent hook server | not built | hooks are about 2 percent of the wait; when the server is down it lets everything through or blocks everything |
| Remembering compiled patterns in the guard | 30 ms a call | too small a gain in the most sensitive file |
| Shorter skill list in the main session | no faster first answer | the right skill loaded less often: 57 of 80 against 69 of 80 |
| Stop waiting when a web page "looks quiet" | up to 75 percent of the text lost | speed that changes the answer is a bug |
| "Web search three times faster" | false | four empty answers are fast, too |
| Porting hooks or the notes search to Rust | not built | minutes to hours a month at best |

## Known limits
- One heavy user, one Windows laptop, virus scanning on. Your shares will differ; that is why step 3 comes before step 4.
- Several "after" values are single runs. Where a value is a median, the evidence page says so.
- The prompt-hook row compares different sessions.

## Sources
- Our tests: [speed tests](../evidence/speed-tests.md), [Rust port tests](../evidence/rust-port-tests.md), 2026-09-02 to 2026-12-22.
- [Hooks reference](https://code.claude.com/docs/en/hooks), Claude Code docs, read 2026-12-23: `args`, `async`, time limits, parallel hooks.
