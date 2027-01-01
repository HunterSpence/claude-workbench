---
title: Tests behind the model and effort choices
topic: models
summary: Published cost and score per effort level for Opus 5.6, Sonnet 5.6, Fable 5.2 and GPT-6.x, our blind report-writer test, coding cost per model, and older October tests, with what each cannot show.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Tests behind the model and effort choices

The advice is in [models and effort](../knowledge/models-and-effort.md). Search lanes have their own page, [web search tests](web-search-tests.md), and so does [ponytail](ponytail-tests.md).

**How we use the two kinds of evidence.** Published benchmarks decide which model is stronger: they are larger and better built than anything we can run. Our own tests decide cost, effort and wiring on our kind of work. Where they disagree, both are shown.

## 1. What one more step of effort buys (published)
**Question:** at which level does more effort stop paying? **Set-up:** eight published benchmarks that print cost and score for every level: FrontierCode 2.0, AA Index v5.1, an internal materials test of Anthropic, CursorBench 4.1, WANDR, HLE-Diamond with and without tools, AutomationBench 1.5. Cost is the geometric mean of the ratios, points the plain mean of the differences. In brackets the worst and best of the eight.

| Step | Opus 5.6 cost | Opus 5.6 points | Sonnet 5.6 cost | Sonnet 5.6 points |
|---|---|---|---|---|
| low to medium | 1.19x | +0.4 [-0.4, +2.0] | 1.30x | +2.7 [-1.0, +5.1] |
| medium to high | 1.33x | +1.8 [-0.3, +4.0] | 1.80x | +4.2 [+1.8, +7.3] |
| high to xhigh | 1.50x | +0.8 [-3.0, +2.0] | 1.68x | +2.5 [0.0, +3.3] |
| xhigh to max | 3.47x | +3.2 [-1.6, +7.0] | 2.40x | +2.0 [-0.1, +4.0] |

**Verdict:** stop at `high`. **Weak points:** points on different benchmarks are not the same unit, and five of the eight curves were partly read off charts (checked against printed labels, within 0.2 points). Data: [`published-points-5-6.json`](data/published-points-5-6.json); a star marks a chart.

## 2. Old setting against new setting (published, same eight)

| Change | Cost | Points | Worst benchmark |
|---|---|---|---|
| Opus 5.5 xhigh to Opus 5.6 high | 0.38x | +11.2 | +4.3 |
| Opus 5.5 high to Opus 5.6 high | 0.71x | +16.4 | +6.5 |
| Opus 5.5 xhigh to Opus 5.6 medium | 0.29x | +9.4 | +1.9 |
| Sonnet 5.5 xhigh to Sonnet 5.6 high | 0.41x | +11.2 | +3.8 |
| Sonnet 5.5 xhigh to Sonnet 5.6 medium | 0.23x | +7.0 | -1.1 |
| Fable 5.2 low to Opus 5.6 low | 0.44x | +10.9 | +0.6 |
| Fable 5.2 high to Opus 5.6 high | 0.29x | +6.2 | -0.9 |
| Sonnet 5.6 high to Opus 5.6 low | 1.11x | +5.9 | +3.9 |
| Sonnet 5.6 xhigh to Opus 5.6 low | 0.66x | +3.4 | +1.4 |

Fable 5.2 against Opus 5.6 at the same level costs 2.2 to 4.1 times as much (geometric mean of the eight benchmarks, level by level: low 2.3,
medium 2.2, high 3.4, xhigh 4.1, max 2.8).

The last two rows of the table matter most: when Sonnet at `high` is not enough, Opus at `low` is the better next step.

## 3. Inside the coding tools (published by one party)
[Artificial Analysis Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents) v2.1, read 2026-12-22. Score at dollars per task, each model in its maker's own command-line tool.

| Model, tool | low | medium | high | xhigh | max |
|---|---|---|---|---|---|
| Opus 5.6, Claude Code | 57.5 at 1.56 | 57.6 at 1.64 | 58.7 at 2.06 | 59.7 at 3.11 | 59.8 at 10.92 |
| Sonnet 5.6, Claude Code | 48.5 at 0.51 | 50.2 at 0.66 | 53.6 at 1.00 | 57.2 at 1.68 | 57.3 at 3.93 |
| Fable 5.2, Claude Code | 48.0 at 2.49 | 53.0 at 2.89 | 58.2 at 7.51 | 58.5 at 15.47 | 55.7 at 44.22 |
| GPT-6.3 Astra, Codex | 34.4 at 0.52 | 50.0 at 1.05 | 53.6 at 2.15 | 53.6 at 3.35 | 55.3 at 6.20 |
| GPT-6.2 Sol, Codex | 37.2 at 0.33 | 45.4 at 0.57 | 47.5 at 0.76 | 49.8 at 0.90 | 48.6 at 1.22 |

Only one level is listed for Opus 5.5 at `medium` (46.8 at 1.88) and `max` (58.2 at 12.61), GPT-6.1 Terra at `max` (48.6 at 1.53), GPT-6 Luna at `max` (25.9 at 0.19) and Haiku 5.5 at `max` (29.6 at 2.25).

**Read it as:** in Codex the knee sits at the same place: Astra gains nothing from `high` to `xhigh`, and Sol peaks at `xhigh`. Haiku at `max` costs more than Sonnet 5.6 at `medium` and scores 20 points less. **Weak point:** the coding tool differs with the model, so this ranks pairs, not models. Data: [`coding-agent-index.json`](data/coding-agent-index.json).

## 4. Where 5.6 is not better (published)
**Long office documents, GDPval-AA v2.1 (Elo):**

| | low | medium | high | xhigh | max |
|---|---|---|---|---|---|
| Opus 5.6 | 1655 | 1655 | 1682 | 1717 | 1766 |
| Opus 5.5 | 1241 | 1593 | 1710 | 1837 | 1866 |

- AA-Briefcase has the same shape: Opus 5.6 leads at `low` and `medium`, ties at `high`, trails at `xhigh` (1702 against 1753).
- **PhysicianBench (clinical tasks):** Opus 5.6 passed 57.8% of attempts, 11.0 points below Opus 5.5. Sonnet 5.6 passed 53.9%, 9.6 below Sonnet 5.5. Both differences are significant (system card, section 8.15.3).
- The `max` column and the clinical figures come from the 5.6 system card; the other levels from Artificial Analysis.

## 5. Our test: who writes the report (2026-12-22)
**Question:** which model and effort should write a report from collected findings? **Set-up:** three decision reports (a hosting plan, a long memo on a public rule, three model APIs). Every writer got the same frozen findings and could open the web. Two blind judges per report, from two model families; 0 to 10.

| Writer | Score | Reports | Cost a report |
|---|---|---|---|
| Opus 5.6 xhigh | 8.82 | 3 | $1.88 to $2.82 |
| Opus 5.6 low | 8.70 | 2 | $1.27 to $1.31 |
| **Opus 5.6 high** | **8.68** | 3 | $1.63 to $2.10 |
| Opus 5.5 xhigh | 8.20 | 1 | $3.09 |
| Opus 5.6 medium | 8.13 | 3 | $1.29 to $1.47 |
| Opus 5.5 high | 5.62 | 2 | $1.08 to $1.21 |

- **The finding that matters is not the score.** The Opus 5.5 writer recommended a plan that was sold out, because it trusted the findings it was given. Every 5.6 writer opened the sources again and caught it.
- `medium` below `low` is a sign of the noise, not of a rule.
- **Verdict:** Opus 5.6 `high`. `low` scored as well; two runs cannot prove it is safe for a report somebody acts on.
- **Weak points:** one run per cell. Every report had an Opus judge, and judges tend to favour their own family (section 8), so the gap between 5.5 and 5.6 rests on the confirmed errors (none or one for 5.6 `high`, two to four for 5.5 `high`), not on taste. Data: [`report-writers.json`](data/report-writers.json).

## 6. Our test: coding cost per model (2026-12-22)
Twelve small tickets on a public full-stack template, one session per ticket, ponytail rules and map on. Cost ratio on paired tickets, 90% interval.

| Comparison | Cost ratio | Completeness (0 to 3) |
|---|---|---|
| Sonnet 5.6 high / Opus 5.6 high | 0.41 [0.37, 0.47] | 3.00 / 2.96 |
| Sonnet 5.6 medium / Opus 5.6 medium | 0.47 [0.44, 0.51] | 3.00 / 3.00 |
| Sonnet 5.6 low / Sonnet 5.6 high | 0.80 [0.71, 0.91] | 3.00 / 3.00 |
| Sonnet 5.6 high / Sonnet 5.5 xhigh | 1.01 [0.80, 1.25] | 3.00 / 2.88 |
| Opus 5.6 high / Opus 5.5 xhigh | 1.13 [0.90, 1.37] | 2.96 / 2.88 |

- **On small tickets 5.6 is not cheaper than 5.5.** The savings in section 2 come from long tasks.
- Small planned tickets belong to Sonnet: the same completeness for less than half the money.
- **Weak point:** nearly every session hit the top of the completeness scale, so a small quality loss would not show. Data: [`ponytail-r5.json`](data/ponytail-r5.json).

## 7. October tests on 5.5 (older; the routing they produced is replaced)

| Question | Result | What is still true |
|---|---|---|
| Does each agent run on its pinned model? | 10 of 10 agents did; the `haiku` alias gave Haiku 5.5 | check it from the transcript after every change |
| What drives an agent's cost? | 1,740 real agent runs re-priced: cache writes 30 to 60% of each agent's cost, output 15 to 30% | context size times price decides, effort comes second |
| Which work goes to the wrong agent? | two blind labelers agreed on 85% of 60 old prompts; 5 of 22 sampled runs of the most expensive agent were work for a cheaper one | a planned code slice does not need the top agent |
| Can Haiku classify? | 60 items: agreement with an Opus labeler 77% and 85%, Sonnet 85%; at 0.07 times the cost | good for plain labels; it over-applied one label that needed judgement |
| What does an effort level cost? | output tokens on four small tasks from `low` to `xhigh`: Sonnet 5.5 3,573 to 5,684, Opus 5.5 3,529 to 5,237, Fable 5.1 3,511 to 7,139; every cell passed | tasks that all pass measure price, never quality |
| Whose effort level does an agent without `effort:` use? | its own model's saved level, not the main session's (2 runs each way) | set `effort:` in every agent file |

The November page on Fable 5.2 lanes is history as well: section 2 shows Opus 5.6 ahead for less.

## 8. Judges favour their own family
In a separate test the same two texts were judged by three models: the Opus judge preferred the Opus text 5 to 1, the Sonnet judge the Sonnet text 4 to 0, and a judge from another vendor split 3 to 3. So compare two models with a judge from a third family, swap the order, and count a win only when both orders agree.

## Not tested
- `xhigh` against `high` for the final checker and for the attacker: those rest on sections 1 to 3.
- Long office documents, clinical work, and tasks that run for hours: published numbers only.
- **Any GPT-6 model.** Section 3 is all we have on them.

## Sources
[Opus 5.6](https://www.anthropic.com/claude-opus-5-6) and [Sonnet 5.6](https://www.anthropic.com/claude-sonnet-5-6) launch pages with their system card, [Artificial Analysis models](https://artificialanalysis.ai/models) and [coding agents](https://artificialanalysis.ai/agents/coding-agents), all read 2026-12-22.
