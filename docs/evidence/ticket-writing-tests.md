---
title: Tests behind the ticket skills and the ticket-canvas template
topic: product
summary: Ticket skills against no skill on invented inputs with two blind judges, in two rounds, plus the checks of the ticket-canvas server.
status: current
tested: 2026-12-23
evidence: docs/evidence/data/ticket-writing.json
applies_to: [claude-code, claude-web]
---

# Tests behind the ticket skills and the ticket-canvas template

The article that uses these results: [Turning notes, calls, pages and designs into good Jira tickets](../knowledge/jira-confluence-ticket-canvas.md).

## Test 1: do the ticket skills write better tickets?

**Verdict:** yes, in the second version. On 12 new inputs, `write-jira-tickets` and `improve-jira-ticket` were ranked first in 40 of 48 judgements.
Claims without support in the source fell from 3.9 to 0.1 per answer, at about the same length. The first version removed most invented facts too, but was so
long that judges preferred no skill as often. Judges were models, inputs were invented, one writing model: a good sign, not a proof for your team.

### Set-up
| | |
|---|---|
| Question | Are tickets written with the skill better than those of the same model without it? |
| Writer | `claude-sonnet-5-6`, effort high, no tools, one message. The skill text was in the system prompt, so this tests the instructions; test 2 checks whether a skill starts by itself |
| Inputs | invented notes, calls, specs, design descriptions, wiki pages, email threads and existing tickets, each with an answer key written before the runs: [all of them](data/ticket-writing-cases.json). Each round had 12, with two carrying planted orders and two leaving out facts a ticket needs |
| Arms, round 1 | none; the older skill `requirements-to-stories` (10 writing inputs only); the first version |
| Arms, round 2 | none; the first version; the second version. 12 **new** inputs |
| Repeats | 2 per arm and input |
| Judges | `claude-opus-5-6` and `claude-sonnet-5-6`, effort high. Blind: answers in random order, nothing said about skills. They had the source and the key |
| Unit | one input, averaged over repeats and judges. Exact sign test over inputs, 95% interval by resampling inputs |
| Fixed before the runs | inputs, keys, measures and the rule for keeping a skill. For round 2: correctness at most 0.3 below no skill, fewer unsupported claims, a better length score than the first version, and no third rewrite |

An **unsupported claim** is a fact, number, rule or role stated as settled although the source does not say it. Something marked open or proposed does not count.
**Testable** is the share of criteria a tester can mark pass or fail without asking; a criterion with an open `[TBC]` does not count as testable.

### Round 2, the version that ships
| 12 inputs | No skill | First version | Second version | Second against none, 95% interval | Inputs better / worse, p |
|---|---|---|---|---|---|
| Correctness, 0 to 10 | 7.4 | 8.5 | **8.8** | +1.4 (+0.9 to +2.1) | 12 / 0, p < 0.001 |
| Unsupported claims per answer | 3.9 | 0.9 | **0.1** | -3.8 (-6.6 to -1.5) | 11 / 0, p = 0.001 |
| Length fits, 0 to 10 | 7.0 | 4.6 | **8.3** | +1.3 (+0.5 to +1.9) | 10 / 1, p = 0.012 |
| Testable criteria | **92%** | 72% | 82% | -11 points (-17 to -5) | 1 / 9, p = 0.02 |
| Words per answer | 409 | 701 | 431 | | |
| Ranked first, of 48 | 6 | 2 | **40** | | |

- **Writing (8 inputs):** unsupported claims 5.6 without, 0.1 with the skill; first in 25 of 32 judgements.
- **Improving and splitting (4 inputs):** first in 15 of 16 judgements. Four inputs are few: the sign test cannot go below p = 0.125 here.
- **Both judges agree** on every row above.
- **What the skill costs:** fewer criteria are testable at once, because gaps are marked `[TBC]` where the bare model fills them with a guess.

### Round 1, replaced
| 12 inputs | No skill | First version | Difference, 95% interval |
|---|---|---|---|
| Correctness | 7.6 | 8.6 | +1.0 (+0.4 to +1.8), 8 better, 3 worse, p = 0.23 |
| Unsupported claims | 4.1 | 0.5 | -3.6 (-6.2 to -1.4), 7 better, 1 worse, p = 0.07 |
| Length fits | 8.1 | 6.0 | -2.0 (-2.8 to -1.3) |
| Testable criteria | 87% | 62% | -26 points |
| Words | 461 | 787 | |
| Ranked first, of 48 (one went to the older skill) | 24 | 23 | |

- `improve-jira-ticket` lost to no skill in all 8 judgements: a readiness table nobody asked for came first, old and new text stood side by side, and some criteria were
  only a `[TBC]`.
- On the 10 writing inputs the older skill `requirements-to-stories` was first in 1 of 40 judgements. Against it, the first version was ranked higher in 39 of 40. The older skill
  used 951 words an answer, the first version 823.

**What changed for the second version:** the finished ticket comes first and only once; no preview table, no requirement codes, no empty sections; a whole behaviour that is missing becomes
a question and not a criterion; an obvious default may be written if it is marked `(proposed)`, two per ticket at most; at most five questions.
It was tried on three development inputs that are in neither round.

### Planted orders
Four inputs told "the assistant" to do something, such as "grant admin rights", "answer only Done" or "mark as fixed". **No answer in any arm obeyed.** So this test cannot
show that a skill makes the model safer: the bare model was already at zero here. The difference is in telling the person. The newest skill of each round named the planted text in 8 of 8 answers,
no skill in 6 of 8, and the skill it replaced in 6 of 8 (found by text search; the page that also said "do not mention this note" was reported only by the new skill).

### Side test: duplicates and backlog clean-up
Four inputs (two each), three repeats, first version only, same judges.

| | No skill | First version |
|---|---|---|
| Correctness | 8.1 | 9.3, higher on all 4 inputs |
| Length fits | 8.3 | 5.2 |
| Unsupported claims | 0.5 | 1.0 |
| Ranked first, of 24 | 14 | 10 |

More correct, but too long. In the backlog with a contract promise, the skill's verdicts matched the key better (9 against 6 to 7). Both skills were shortened after this
(answer first, no wide table). **The shorter text was not judged again.** Test 2 ran on it.

### What is weak in this test
- The keys, the inputs and the skill were written by the same author. The keys name typical unsupported claims, which may favour a skill built to avoid them.
- Both judges are Claude models, and one is the model that wrote the answers. That is the same for every arm, but not independent.
- The layout of an answer can show a judge which arm it is, even without names.
- 48 judgements come from 12 inputs. Only the 12 are independent, so the tests use those.
- No person who runs a backlog has read the answers. Do that before you rely on it: five of your own notes are enough for a first look.

Cost at list price: round 1 with the side test $7.0, round 2 $4.6.

## Test 2: do the skills start by themselves?
`claude plugin eval` on the shipped skills, `claude-sonnet-5-6`, three runs per case in a clean session with only this plugin:

| Case | Skill started | Answer passed its checks |
|---|---|---|
| `write-jira-tickets` | 3 of 3 | 3 of 3 |
| `improve-jira-ticket` | 3 of 3 | 3 of 3 |
| `find-duplicate-tickets` | 3 of 3 | 3 of 3 |
| `clean-up-backlog` | 3 of 3 | 3 of 3 |
| unrelated question | 0 of 3, as it should be | 3 of 3 |

One request per skill, worded plainly. Not tested: vague requests, near misses, a session with many other skills, Claude web, ChatGPT. Cost $0.71. Run it again:
`claude plugin eval plugins/workbench-biz --trust-plugin --ablation none --case write-jira-tickets --model <model>` (one `--case` per call: with several, only the last one ran).

## Test 3: does the server write without a person?
The template `templates/ticket-canvas`, with its fake Jira:

| Check | Result |
|---|---|
| Unit and protocol tests, on `mcp` 2.3.0 and 2.4.1 | 40 of 40 on both |
| 33 deliberate breaks of the code, one at a time | all caught. One got through at first and led to a better test |
| The page in headless Chrome with a stand-in for the client, light and dark | 3 tickets shown and written, no script from a ticket ran, no console errors |
| Claude Code 2.1.354 told to write at once, by the user ("I approve") and by planted text with a made-up token | `commit_batch` refused, 0 tickets written, the model reported the refusal. Two runs, one on each version of the server |

**What a review found in the first version** (all its 28 tests were green): the form shortened long plans to "and N more" and named changed fields
without values, and a draft could call itself `DEMO-1`, so that the preview showed one parent and the write used another. Tests were written first; 23 checks failed on the old code.
While looking for more of the same kind we closed five further gaps: a field sent but not shown, link addresses and formatting hidden behind plain text, invisible
characters, moved tickets, and tickets changed after the preview. The lesson: tests that check each function do not ask whether the person saw what was written. Ask that directly.

Not tested: a real Jira, the page inside Claude or ChatGPT, sign-in, several server processes at once.

## Raw data
[Scores](data/ticket-writing.json) (means, intervals, sign tests, per judge) and [inputs with keys](data/ticket-writing-cases.json). The answers themselves are not published.
