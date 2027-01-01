---
title: Tests of ponytail, all rounds
topic: tokens
summary: Six rounds of ponytail tests from single answers to agent sessions on Opus, Sonnet and Fable 5.2 to 5.6, with cost ratios, completeness, how the rules were delivered, and which tests were wrong.
status: current
tested: 2026-12-22
applies_to: [claude-code]
---
# Tests of ponytail, all rounds

[Ponytail](https://github.com/DietrichGebert/ponytail) (MIT) is a rule text that makes a coding agent write the smallest complete change. The advice is in [ponytail](../knowledge/ponytail.md).

**The test bed of rounds 2 to 5.** Twelve one-line tickets on a public full-stack template (`fastapi/full-stack-fastapi-template` at `cd83fc1`): six backend jobs and six frontend jobs that invite over-building. One headless Claude Code session per ticket and arm, in a fresh copy. Two blind judges (Opus 5.5 and Sonnet 5.5) score completeness 0 to 3 and over-building. Every session is checked for proof that its rule text really arrived. Cost ratio = geometric mean over paired tickets against no ponytail, 90% interval over tickets. Below 1 is cheaper.

## Round 1: single answers, no tools (2026-10-06)
Opus 5.5 and Sonnet 5.5 at `high`, 16 tasks plus 6 stress tasks, every ponytail level, caveman, "be brief", and a 56-word plain block; 1,128 graded answers.

| Text | Opus bill | Sonnet bill | Explanations that miss a point |
|---|---|---|---|
| none | 1 | 1 | 0% |
| ponytail lite or full | +0.9% [-1.6, +5.4] | +3.5% to +5.7% | about 12% |
| ultra levels, caveman | -3.3% (caveman) | +1.4% (caveman) | about 35% |
| ponytail and caveman together | | | about 48% |
| "be brief." | -8.2% [-9.1, -7.1] | -6.0% [-7.2, -4.8] | about a third |
| plain block | -2.5% [-5.0, +0.4] | about 0 | 0% |

- Code stayed right: 0 failures in 837 code, bug-fix and reasoning answers.
- Two runbooks written under compressed rules held a command that does nothing.
- **What was wrong with this test:** toy tasks in one turn cannot show a saving that comes from fewer turns, and in some runs the rules had silently not arrived (6 of 16 in one arm: the hook timed out). We first read it as "ponytail does not pay". Round 2 reversed that.

## Round 2: agent sessions (2026-10-06)
Two repetitions, 138 of 144 sessions valid. Plugin 4.10.0 at `full`.

| Arm | Opus 5.5 xhigh | Sonnet 5.5 high |
|---|---|---|
| ponytail | 0.47 [0.37, 0.59] | 0.77 [0.66, 0.89] |
| plain block | 0.51 [0.44, 0.58] | 0.69 [0.59, 0.78] |

- Turns fell by about half on Opus and a quarter on Sonnet. **Fewer turns is the saving**, not shorter text.
- Tickets that invite over-building saved most (Opus 0.31); plain backend tickets less (0.70).
- Completeness moved by 0.06 at most, no security gap. 122 of 138 sessions had full marks from both judges, so small losses would not show.
- Test lines fell from 78 to 19 a session on Opus.
- The plain block was tuned on the same tasks, so its number is optimistic.

The table counts each ticket once. Pooled over sessions the Opus saving is 57%. Data: [`ponytail-r2.json`](data/ponytail-r2.json).

## Round 3: how the rules arrive (2026-10-19)
Both 5.5 models at `xhigh`, 264 sessions over the day.

| How the rules arrive | Opus 5.5 | Sonnet 5.5 |
|---|---|---|
| **System prompt, plus a map of the code base** | **0.36 [0.29, 0.46]** | **0.41 [0.34, 0.51]** |
| Upstream plugin with its map | 0.37 [0.29, 0.46] | 0.51 [0.42, 0.62] |
| System prompt, no map | 0.42 [0.34, 0.51] | 0.51 [0.42, 0.60] |
| Upstream plugin, map off | 0.47 [0.37, 0.58] | 0.61 [0.51, 0.72] |
| Hook at the first code read or write | 0.62 [0.53, 0.72] | 0.66 [0.57, 0.77] |
| Hook at the first code write only | 0.85 [0.76, 0.94] | 0.96 [0.88, 1.05] |

- **A hook that waits for the first write loses most of the saving.** By then the agent has read, planned and decided.
- Level `ultra` against `full`: 1.05 and 1.02, a tie. Text 5.3.2 against 4.10: 1.01 and 1.05, a tie at about half the length.
- Rules in an output style, added to the plugin: 1.09 and 1.04, nothing gained.
- Completeness 2.88 to 2.92 in every arm.
- **Weak point:** the harness had no shell. Real sessions often read code through the shell, which does not fire a read hook.

Data: [`ponytail-r3.json`](data/ponytail-r3.json).

## Round 4: Fable 5.2 at high (2026-11-10)
36 sessions, one per cell. Rules and map 0.50 [0.37, 0.65], hook at the first read 0.66 [0.54, 0.77]. Completeness 2.96 and 2.92 against 3.00. Data: [`ponytail-r4.json`](data/ponytail-r4.json).

## Round 5: Opus 5.6 and Sonnet 5.6 (2026-12-22, current)
Text 5.3.2 at `full`, 180 sessions, one per cell. Dollars per ticket at list prices.

| Model and effort | None | Hook at first read | Rules and map | Hook ratio | Rules and map ratio | Completeness (none, hook, rules) |
|---|---|---|---|---|---|---|
| Sonnet 5.6 medium | $0.121 | $0.111 | $0.107 | 0.91 [0.87, 0.95] | 0.86 [0.77, 0.98] | 3.00, 3.00, 3.00 |
| **Sonnet 5.6 high** | $0.147 | $0.125 | **$0.114** | 0.85 [0.80, 0.90] | **0.76 [0.68, 0.84]** | 3.00, 3.00, 3.00 |
| Opus 5.6 medium | $0.286 | $0.254 | $0.235 | 0.87 [0.79, 0.94] | 0.79 [0.70, 0.87] | 2.88, 2.83, 3.00 |
| **Opus 5.6 high** | $0.380 | $0.353 | **$0.288** | 0.91 [0.85, 0.97] | **0.73 [0.64, 0.82]** | 3.00, 3.00, 2.96 |
| Sonnet 5.6 low | | | $0.096 | | | 3.00 |
| Sonnet 5.5 xhigh | | | $0.108 | | | 2.88 |
| Opus 5.5 xhigh | | | $0.236 | | | 2.88 |

- **It still pays, but less.** On Opus 5.5 at `xhigh` the same text cut the cost by more than half (Sonnet 5.5 at `high`: 23%); on Opus 5.6 by about a quarter. The 5.6 models over-build less, so there is less to cut.
- Source lines per ticket fall from 91-99 to 53-67.
- **Weak points:** one session per cell, small tickets, a scale at its ceiling. The hook arm fired on `Read` only, in a harness without a shell.

Data with every session: [`ponytail-r5.json`](data/ponytail-r5.json).

## Round 6: what others published

| Source | Set-up | Result |
|---|---|---|
| Ponytail's author, version 5 | Opus 5.5, 39 tasks, 5 runs | cost -26%, code -53%, risky logic with a test 98% against 68% |
| JetBrains | Sonnet 5 medium, 80 tasks | cost -10.3% (p = 0.004) |
| An issue and a pull request in its own repository | single answers, Sonnet 5 and Opus 5 | cost +6.9% against a one-line prompt, and +11% |

They agree with our split: agent sessions get cheaper, single answers do not. The first row is the author's own test. We read these pages on 2026-10-06 and 2026-10-19 and did not open them again for this page.

## Lessons for any such test
1. **Prove that the rule arrived in every session.** Read it back from the transcript.
2. Keep an arm that must win (a positive control). If it does not, the test is broken, not the idea.
3. Test on the work you really do: turns, not single answers.
4. "No difference" on a scale where everybody has full marks says nothing.
