---
title: Tests of session saves, December 2026
topic: memory
summary: What a session save costs, what it loses, eight writer models compared, and a background writer and a gap list that were built, tested and dropped.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Tests of session saves

The design is in [the save system](../knowledge/save-system.md). Counts: [`data/save-tests.json`](data/save-tests.json). Transcripts, statements and notes are private.
All runs come from one person's sessions.

## 1. Where the time goes
29 real saves: median 72 s, 8 round trips, about 6,700 output tokens.

| Part | Share |
|---|---|
| The model thinking and writing | 66% |
| Writing notes through the shell | 14% |
| The closing step (index, push) | 12% |
| Reading files | 2% |
| Opening step, merge of the state file | under 1% |

Running index and push in the background cut the wait of the closing step from about 9 s to 0.3 s, with the same end state (5 runs on a copy, simulated index run).

## 2. What is lost
**486 lasting statements** the user made in 17 days (decisions, rules, facts), each looked up in every store.

- 17 were in no store (3.5%): 10 left out by a session that did save, 4 in sessions with no later save, 3 only in a journal entry that was deleted after 7 days.
- 23 of 135 fresh ones (17%) were kept, but weaker than the user said them.
- **What was wrong:** the first count said 13% missing. More than half of those were stored; one keyword search had missed them. Check "missing" with several wordings and by hand.
- That first round also read only normal user messages. Messages typed while a turn runs, and answers in dialogs, are stored elsewhere: 607 of 2,140.
- A script that lists the user's own messages word for word holds 449 of 451 known statements. The other two are passwords, withheld on purpose. Whether the list raises recall later is **not measured**.

## 3. What can be answered later
171 checked questions about 20 old sessions, answered from the notes: 122 right (71%), 42 partly, 3 not found, 3 wrong, 1 stale.

## 4. Which model writes best
Each writer got the same condensed session log. A grader saw only the lines it stored. Wrong lines were judged against the log, with planted errors mixed in.

**First round: 4 sessions, 34 questions** (31 of 32 planted errors caught)

| Writer | Right | Wrong lines | Time | Cost |
|---|---|---|---|---|
| The session itself | 71% | 12 of 99 | | |
| Opus 5.6 xhigh | 62% | 0 of 89 | 249 s | $0.94 |
| Opus 5.6 high | 68% | 0 of 85 | 152 s | $0.67 |
| Opus 5.6 medium | 56% | 0 of 80 | 118 s | $0.59 |
| Opus 5.6 low | 62% | 1 of 77 | 97 s | $0.51 |
| Sonnet 5.6 high | 53% | 0 of 84 | 141 s | $0.45 |
| Sonnet 5.6 medium | 56% | 0 of 64 | 82 s | $0.28 |
| Haiku 5.5 high | 38% | 2 of 82 | 362 s | $0.07 |

34 questions cannot rank these; the intervals overlap. The round only chose who went on.

**Second round: 20 unseen sessions, 173 questions** (159 of 160 planted errors caught)

| Writer | Right | Interval | Wrong lines |
|---|---|---|---|
| The session itself | 66% | 59 to 74 | 21 of 369 (5.7%) |
| Opus 5.6 low | 66% | 60 to 73 | 3 of 540 (0.6%) |
| Sonnet 5.6 medium | 53% | 47 to 60 | 4 of 378 (1.1%) |

Together, the session and Opus low answered 87% of 207 questions, against 67% for the session alone. That number led to the next build, and it misled us.

## 5. The background writer: dropped
It wrote notes by itself after each save. Five reviews found ways to get something wrong into the notes: a forged rule, a password, a private line, a lost edit. Its tests were green each time.
Every fix opened another case. It never went live.

## 6. The gap list: dropped
The safe form: a second model only lists what the notes lack, and a judge takes or refuses each line.

- 9 unseen sessions, 45 questions: **30 right with it, 29 without** (2 won, 1 lost). The mark was p < .05.
- 85 lines listed, 36 taken, none of those wrong. $0.17 to $0.30 a list, plus the tokens to judge it.
- **Lesson:** two full writers that complete each other say nothing about a list of gaps. Test the thing you will ship, on fresh sessions.

## 7. A hook that repeats the user's words after compaction: withdrawn
It looked like a large gain until we read the whole record: Claude Code already did it. See [compaction tests](compaction-tests.md), section 3.

## 8. An accident worth knowing
A test suite started the save driver with the live session's id and transcript in its environment. It began 31 paid model runs. Now the tests remove that id first, and
a model call is refused unless the run is live or the test names a fake model.
