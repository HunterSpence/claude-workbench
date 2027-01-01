---
title: Test a tool, a prompt or a model so that the result means something
topic: quality
summary: How to test and how to test the test - published evidence first, positive control, shuffled control, blind judges and their bias, noise floor and ties, held-out and sealed sets, pre-registration - with our own invalid tests as examples.
when: A decision costs money or time every day, or is hard to undo.
status: current
tested: 2026-12-22
evidence: docs/evidence/code-review-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take: [instructions/rules/test-validity.md, docs/knowledge/testing-method.md]
---
# Test a tool, a prompt or a model so that the result means something

## In short
- Three steps: look for **published** results, **test** on your own work, then **test the test**.
- A test that cannot fail says nothing. Give it one case that must win (positive control) and one that must not (shuffled or empty control).
- Write down the mark before you run: what is measured, which number means yes, what you do if it fails.
- A difference smaller than the difference between two runs of the same thing is a **tie**. Say tie.
- A failed test rejects the idea only if the test was valid. Otherwise the word is **untested**.

## What we do and why
### The checklist
| When | Check | What went wrong for us without it |
|---|---|---|
| Before | **Published evidence and who made it.** R0 the author, R1 one independent repeat, R2 two or more | a reranker praised by its author made our notes search worse |
| Before | **Positive control.** First repeat a known effect in your set-up | our first test of a coding-style plugin showed no gain. Its set-up could not have shown one |
| Before | **Same kind of work** as the tool is made for | that test used one-question toy tasks; the plugin is made for long coding sessions |
| Before | **How big must the effect be to be seen?** | with 33 to 43 questions we could only see differences of about 0.13 or more |
| Before | **The strongest rival** you know, at its best setting | a new search against a badly set-up old one always wins |
| During | **Was it really on?** Look into the running session, count its calls | in 6 of 16 runs the plugin had not loaded: its start hook had run out of time. We had compared nothing with nothing |
| During | **No silent skips.** A missing part fails the run | 107 tests had been skipped without anyone noticing |
| During | **Read the exit code itself**, not that of a pipe behind it | a test piped into `tail` is green when `tail` is |
| During | **A quiet machine** for time measurements | times from a loaded PC are thrown away, not averaged in |
| After | **Interval or exact test**, not only the average | a common shortcut for 95 percent intervals covered 91.5 percent with 33 questions |
| After | **One change at a time** | a gain of 15.6 points came from another part than the one we had praised |
| After | **What got worse?** Count both directions | +19 and -4 is another story than +15 |
| After | **Look at the winners by hand** | "three times faster" was four empty answers |

### Controls
| Control | Question it answers | Example |
|---|---|---|
| Positive | Can this test see an effect at all? | plant one known bug; the reviewer must find it |
| Shuffled | Is it the content, or just more text? | search with two extra phrasings per question: 73 to 76 hits of 82. The same with the phrasings of **another** question: 61. So the content counts |
| Same against same | How big is the noise? | the old program against the old program: 1 ms apart, so 80 ms is a gain |
| Planted answers for the judge | Is the judge awake? | 48 planted answers, right and wrong: 46 judged correctly. The two others turned out to be badly planted |
| One rule removed | Does the safety test notice? | 878 lost refusals reported, as it should |

### Judges
- **Blind.** The judge gets the answers in random order without names. Remove lines that say which model wrote them.
- **A judge likes its own family.** The same two texts: an Opus judge said 5 to 1 for Opus, a Sonnet judge 4 to 0 for Sonnet, a judge from a third company 3 to 3. Compare models with a judge from another family, or with two judges from two families.
  Published work names the same bias, and one for the answer shown first ([2306.05685](https://arxiv.org/abs/2306.05685)).
- **Swap the sides.** Judge each pair twice with the order changed. Only a win in both counts.
- **Show the whole answer.** Shown only the last paragraph, our judge passed 14 of 22; with the full text 17 of 22.
- **Give it the facts.** "Which is better" measures style. "Which of these five facts are right, here is the source" measures truth.
- **Look for the ceiling.** When 122 of 138 answers get full marks, the scale can only find disasters.

### Noise and ties
Read the same 92 questions twice with the same set-up: 13 answers changed from right to wrong or back, 14 percent. So one run of about 90 questions cannot show an improvement of 10 points. Three ways out: more questions, a measure that does not
change between runs (was the right note in the list, yes or no), or pairs (both versions on the same question, count only the differences).

**Pairs, the simple exact test.** Count the questions that only A got right and those that only B got right. The rest says nothing.
```python
from math import comb
def p_value(only_a, only_b):
    n, k = only_a + only_b, min(only_a, only_b)
    return min(1, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1
```
`p_value(9, 1)` is 0.02: probably real. `p_value(2, 0)` is 0.50: a tie, however good it looks.

### Sets of questions
| Set | Use | Rule |
|---|---|---|
| Work set | build and tune | look at it as often as you like |
| Held-out set | the decision | once. After that it is part of the work set |
| Sealed set | the last word, later | nobody reads it, not even to "just check". We keep 35 questions unread for the next rival |

Split **by document or project**, not by line: a change that repaired the errors of one text we had tuned on lost on others.

### The mark, written before the run
```text
Question:   does a second phrasing help the notes search?
Measure:    right note in the first five, 82 questions nobody has tuned on
Yes, if:    at least 2 more hits, at most 2 lost, and the shuffled control does NOT reach this
Cost limit: median time at most 1.5 times
If no:      drop it, write one line in the ledger
```
It works in both directions. One of our own search changes was better in all nine sets, but its gain on new questions was +0.027 where we had asked for +0.05. By our own mark it had failed, and we wrote "failed". It shipped anyway, for its large gain on old archive notes, with that word beside it.

## How it works inside: a small test in one afternoon
1. **Collect 20 real tasks** of yours with a known good result. Remove names.
2. **Write the mark** into a file with today's date. Commit it.
3. **Run both versions** on all 20, each in a fresh session, same model, same effort. Save every output as a file.
4. **Check that the change was on**, in at least three sessions.
5. **Score:** facts first (right, wrong, missing), then a blind judge on the rest.
6. **Count pairs**, compute the p value above.
7. **Read all cases where the versions differ.** That is where you learn the most.
8. **Write four lines:** result, interval or p, cost, what was wrong with the test.

## When it fits, when it does not
| Decision | Effort |
|---|---|
| Easy to undo, costs nothing | try it for a week. No test |
| Costs money or time every day | 20 pairs |
| Hard to undo, or others depend on it | controls, held-out set, written mark, second judge |
| "Everybody uses it" | look for one independent number first; most often there is none |

## Take only this piece
1. **See what is there:** does your team already have an evaluation set? Use that one.
2. **Copy the mark block** and the `p_value` function.
3. **Take the short rule file** `instructions/rules/test-validity.md` if you want Claude to ask these questions by itself. Compare it with your own rules first; it is loaded in every session.
4. **Try it once** on something you already know. Expected: the test confirms it. If not, repair the test before you use it for something new.
5. **Undo:** remove the rule file.

Longer guide for search and question sets: `docs/howto/48-build-an-eval.md`.

## With GPT / Codex
Same. For a comparison between Claude and GPT models let neither family judge alone: use one judge of each and count only the cases where both agree.

## Tried and dropped, our invalid tests
| Test | Said | Why it was wrong | Later |
|---|---|---|---|
| Coding-style plugin on toy tasks | no gain | wrong kind of work, plugin not loaded in some runs | sessions cost 0.47 of the price on Opus 5.5, 0.77 on Sonnet 5.5 |
| Skill list as bare names, "which skill would you choose?" | no loss | choosing from a list is not noticing in real work | real sessions: 57 of 80 instead of 69 |
| Notes search "weak with several notes" | 35 of 70 | an old model and 40 questions in one session were the weak part | 58 of 70 with the same search and a new reader |
| Session saves "lose 13 percent" | 13 percent | one keyword search per statement; more than half of the "lost" ones were there | 3.5 percent |
| Replay of a guard's quote check | all equal | the harness gave every call the first call's answer | repaired |

## Known limits
- The checklist makes tests slower. For small choices it is too much; the table above says when.
- Twenty pairs find large effects only.
- Our own sets come from one person's work.

## Sources
- Our tests: [code review](../evidence/code-review-tests.md), [hooks and guards](../evidence/hook-and-guard-tests.md), [speed](../evidence/speed-tests.md); the tests of notes search and of models have their own evidence pages.
- [Judging LLM-as-a-Judge](https://arxiv.org/abs/2306.05685): position, verbosity and self-preference bias; read 2026-12-23.
