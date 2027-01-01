---
title: Tests of hooks and guards
topic: quality
summary: How a command guard was tested - replay of recorded calls, rewrapped rows, planted bugs, time limits, false blocks and five review rounds, in counts only.
status: current
tested: 2026-12-22
applies_to: [claude-code]
---
# Tests of hooks and guards

The lessons are in [hooks and guards](../knowledge/hooks-and-guards.md). Counts are in [`data/guard-tests.json`](data/guard-tests.json). This page names no rule, no pattern and no bypass on purpose: a
public list of them would help the wrong side. A "guard" here is a `PreToolUse` hook that reads each shell command and can refuse it.

## 1. Does the new guard still refuse everything the old one refused? (2026-12-22)
- **Set-up.** Every test row that must be refused was wrapped in 18 Bash and 6 PowerShell shapes: in a variable, a function, a loop, a pipe, a nested shell and so on. The old and the new guard judged each one. Then the
  same for all real calls of 21 days.

| Input | Calls | Refused by the old guard | Lost in the new one | New refusals |
|---|---|---|---|---|
| Wrapped test rows | 20,916 | 17,992 | **0** | 1,199 |
| Recorded calls, 21 days | 75,627 | 54 | **0** | 5, all test scripts of the guard itself |
| **Together** | **96,543** | 18,046 | **0** | |
| Control: the new guard with one rule taken out | 1,596 | 1,104 | 878 | 324 |

- **Verdict.** Merged. The control shows that the test can fail.
- **Limit.** "Nothing lost" says nothing about commands that both versions let through.

## 2. Three rounds that failed before (2026-12-22)
| Round | Idea | Own tests | A second reviewer then found |
|---|---|---|---|
| 1 | narrow the rules that block harmless text | 3,546 rows green, replay of 73,765 calls: 0 new blocks | 7 findings: 6 ways in which a refused command now passed, and one false block left |
| 2 | one shared parser **replaces** the way each rule cuts the command | green, 0 lost in the replay | 10 findings, 4 of them critical: refused commands now passed |
| 3 | the same parser, findings fixed | green | 10 findings, 2 critical |
| 4 | the old rules stay as they are, the parser may only **add** refusals | green, section 1 | no lost refusal; 9 findings, 5 of them in a new exception that let unchecked files through. The exception was cut to one exact form |

The replay of real calls showed no real loss each time, because in real work nobody writes the shapes that matter. The wrapped rows of section 1 were built after round 3.

## 3. False blocks (2026-09-29 to 2026-12-19)
- 30 days, 62 refusals read one by one: 33 had stopped legitimate work. One rule was wrong 21 out of 21 times, always because a word stood in a text and not in a command.
- One install check was wrong in 27 of 29 refusals. After it was limited to the head of a statement, a replay of 132,447 calls went from 81 to 12 refusals, all 12 correct.
- **"This only reads, so let it through" failed twice.** On 2026-10-04 an exemption for reading commands was live for about two hours; reviewers found more than 20 ways to use it. On 2026-11-01 an exemption for
  quoted text leaked 16 forms, then 11 more after the fix. A replay showed that it had rescued **0 of 447** past calls. It was deleted.

## 4. Time limits (2026-09-26 to 2026-12-22)
- A syntax check inside the guard could wait 15 seconds, while the hook itself had 10. Claude Code then cancels the hook and runs the command unchecked. The logs showed 4 such cases in 10 days. The inner limit is now
  5 seconds and the outer 30, since 2026-12-22 60.
- 506 hook errors in three weeks, 338 of them on one day with ten parallel test jobs. All were hooks with 5 or 10 seconds. Hooks of one event run in parallel, so a longer limit costs nothing on a good day.
- On 2026-12-22 a starved PC took more than 30 seconds for one harmless command, and the guard, set to block when it fails, refused it. That is the price of failing closed.
- A byte-order mark at the start of the hook's input made four hooks fail open five times. Read the input as `utf-8-sig`.

## 5. A gate that could not see its own hole (2026-12-18)
An older gate built its inputs from the old guard's own test rows. A new exception passed it, although it opened a hole, because no old row had that shape. And the list of allowed changes used the patterns of the
**new** guard, so a narrowed rule excused itself. Fixes: judge exceptions with the old or a fixed pattern, and keep one planted hole as a control. With the planted hole the gate now reports 217 violations.

## 6. A stop hook that blocked good replies (2026-12-22)
A hook reads the last reply and stops it when it hands back work that could still be done. In one day it stopped 12 replies; 7 of them were a question with a recommendation, which another rule had asked for. The fix was tested
on 2,425 real replies: 84 stops before, 77 after, and the 7 differences were read one by one. Two of our own rules had contradicted each other.

## 7. Speed
See [speed tests](speed-tests.md), sections 3, 6 and 8.

## What was wrong with these tests
- The people who wrote the rows also wrote the rules. The wrapped shapes are ours, too. A stranger would think of others.
- Replays use the calls of one user on one machine.
- The number of test rows (61 in September, 3,774 in December) is not a measure of safety: rounds 1 to 3 were green each time.
