---
title: Error audits, counts and what held
topic: quality
summary: Ten audits of red errors in Claude Code sessions from September to December 2026 - counts by class, which fixes held, which came back, and how the counts mislead.
status: current
tested: 2026-12-22
applies_to: [claude-code]
---
# Error audits

What we built from this is in [errors and the learning loop](../knowledge/errors-and-learning-loop.md). Only counts and class names leave our machine: error texts can hold paths, commands and credentials.

## 1. Method
- **Source.** The session files of Claude Code under the `projects` folder of its configuration, subagents included. A failed tool call is a result marked `is_error`; API errors and hook errors are separate rows.
- **Classes.** One classifier with ordered rules: the first rule that matches names the class. Each class has a status: noise, external, model slip, a guard doing its job, repeated and fixed, came back.
- **Trap.** Claude Code deletes session files after 30 days (`cleanupPeriodDays`). A two-month window cannot be read again later. Keep the extracted counts, not the texts.

## 2. The audits
| Date | Window | Failed tool calls | API errors | Hook errors |
|---|---|---|---|---|
| 2026-09-29 | 19 days | 1,443 in all | | |
| 2026-10-01 | 4 days | 499 | 36 | 1 |
| 2026-10-04 | 4 days | 437 | 18 | 4 |
| 2026-10-19 | 21 days | 2,819 | 156 | 506 |
| 2026-10-25 | 6 days | 651 | 17 | 3 |
| 2026-11-01 | 51 days | 4,595 | 175 | 509 |
| 2026-11-21 | 62 days | 5,488 | 220 | 514 |
| 2026-12-18 | 3 months | 3,535 | | |
| 2026-12-22 | 1 day, 37 sessions | 102 | | |
| 2026-12-26 | 7 days | 1,433 | | |

Windows overlap, so do not add them up. Data: [`data/error-audits.csv`](data/error-audits.csv).

**Rate.** 1,047 failed calls in 77,685 calls = **13.5 per 1,000** (2026-11-06). Without one-off task noise: 4.7 per 1,000.

## 3. What the errors are (62 days to 2026-11-21, 6,222 errors, 99 classes)
| Class | Errors | Share |
|---|---|---|
| One-off task noise: a probe that finds nothing, a script in progress | 3,487 | 56% |
| Repeated, fixed in an earlier audit, held | 957 | 15% |
| Outside: sites, network, quotas | 524 | 8% |
| Slip of the model: wrong path, wrong parameters | 358 | 6% |
| A guard doing its job | 354 | 6% |
| Repeated, fixed earlier, **came back** | 224 | 4% |
| Platform or upstream bug | 208 | 3% |
| Repeated, fixed in this audit | 97 | 2% |
| Waits for a decision of the owner | 13 | 0% |

**Reading.** Most red lines are work, not faults. Counting guard refusals as errors made one early audit look worse than it was: 42 of its 200 newest errors were guards that did the right thing. About a fifth of all errors
(957 + 224 + 97) came from causes that one change can end.

## 3b. Why a step shows red (7 days to 2026-12-26, 1,433 failed calls, subagents included)
| Cause | Calls | Share | What we did |
|---|---|---|---|
| A Python traceback in a script being written | 335 | 23% | nothing: that is work |
| The page reader: the site said 404 or refused, and the tool exited with 3 | 297 | 21% | an answer of the site is exit 0 now; 3 only when nothing answered |
| A last look-up that found nothing (`grep`, `diff`) | 226 | 16% | a hook prints the status instead ([lesson 11](../knowledge/hooks-and-guards.md)) |
| A guard or permission said no | 167 | 12% | by design |
| A test that was meant to fail first | 111 | 8% | by design |
| Everything else | 297 | 21% | |

Two causes that one change each can end made up 37% of the red. Neither was a fault: both were an exit code that said "failed" for "nothing there".

## 4. Which fixes hold (2026-11-06)
| Kind of fix | What happened after it |
|---|---|
| Written as a rule in an instruction file | the same mistake came back **32 times** in under 12 days |
| Written as code: a hook that rewrites the command, a changed default, a repaired script | 0 to 4 times per class, mostly 0 |

8 of 19 fixed classes seen in the window had come back. From the first incident to the fix it took 12 days in the middle (28 classes), because fixes only landed on audit days.

Examples of both kinds:
- **Held.** Hook time-outs (493 errors; one in the week after hooks started directly and got 30 s). A tool missing for Windows programs (39, 0 after). A TLS bug (79, gone with a new Claude Code version).
- **Came back.** Subagents that wait with `sleep` and are refused: a rule cut it, 28 in the six days before and 5 in the week after, but it never went to zero. Claude Code refuses that call before any hook runs, so no hook can catch it.
- **The rule was the cause.** A line that holds only `|| true` fails with a syntax error. 19 errors came from our own instruction "end the chain with `|| true` on its last line", copied in three files. Rewording the
  instruction and one repair in the hook ended it.

## 5. The state of the log (2026-12-23)
The fix log holds 436 rows since 2026-12-18: 190 fixed, 130 noise, 65 by design, 41 outside, 10 open. The registry of lessons that are shown at the moment of the error holds 31 rows: 20 point to a rule, 11 to a guard or code.

## 6. What was wrong with the counts
- One stubborn session can fill a class. Count sessions beside errors.
- Our replays of old commands returned a remembered answer for months ([hook tests](hook-and-guard-tests.md), [speed tests](speed-tests.md) section 8).
- The capture hook wrote no `kind` field, so the daily count read 0 hook rows on 48 days in a row. A zero from a counter that has never counted is not good news.
- The error rate moves with the kind of work: parallel test days had three times as many errors as quiet days.
