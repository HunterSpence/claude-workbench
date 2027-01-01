---
title: Tests of code review by a model
topic: quality
summary: Six review set-ups on eleven past changes with known defects, scored blind, with cost, p values, and what an independent second review found in one week.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Tests of code review

What to do with this is in [code review](../knowledge/code-review.md).

## 1. Which review finds the most per dollar (2026-12-22)
- **Question.** We gated changes with our strongest model and a general review prompt. Is there something better or cheaper?
- **Set-up.** Eleven past changes from our own repositories. Nine had defects we found only later: 21 known defects. Each change was put in a sealed repository that ends at that change, so
  the reviewer could not see the later fix. One run per reviewer and change. Costs are list prices.
- **Scoring.** Another run (Sonnet 5.6) got all reviews of one change in shuffled order without names, the list of known defects, and the code. It sorted every finding: known defect,
  other real defect, minor, wrong.
- **Control.** Three false findings were planted in a separate run. The scorer rejected all three.

| Reviewer | Changes | Known defects found | Other real defects | Wrong | Cost per change |
|---|---|---|---|---|---|
| **Run-the-code prompt, Sonnet 5.6 high** | 11 | **14 of 21** | 42 | 0 | $0.59 |
| Built-in `/code-review`, Sonnet 5.6 high | 11 | 12 of 21 | 39 | 0 | $0.46 |
| Gate agent with our usual prompt, Opus 5.6 high | 7 | 11 of 15 | 19 | 0 | $1.21 |
| The same usual prompt, Sonnet 5.6 high | 4 | 4 of 10 | 14 | 0 | $0.49 |
| Automatic commit review plugin | 7 | 3 of 12 | 5 | 0 | $0.45 |
| Run-the-code prompt, Opus 5.6 high | 1 | 0 of 1 | 4 | 0 | $2.18 |

Rows cover different changes, so compare only pairs:

| Pair, same changes | Both | Only the first | Only the second | Neither | Exact p | Cost |
|---|---|---|---|---|---|---|
| Run-the-code against gate agent, 7 changes | 11 | 2 | 0 | 2 | 0.50 | $4.04 against $8.46 |
| Run-the-code against built-in review, 11 changes | 11 | 3 | 1 | 6 | 0.62 | $6.53 against $5.09 |
| Run-the-code against the usual prompt on the same model, 4 changes | 4 | 5 | 0 | 1 | 0.06 | $2.27 against $1.95 |
| Run-the-code against the commit review, 7 changes | 3 | 6 | 0 | 3 | 0.03 | $4.05 against $3.14 |

- **Verdict.** 13 of 15 defects at $0.58 a change against 11 of 15 at $1.21. "Cheaper" is proven for us: it held in 7 of 7. "Finds more" is **not** proven: two extra defects are inside the
  noise. With 15 defects only a gap of about 40 points would have counted.
- **The prompt mattered more than the model.** The same Sonnet found 4 of 10 with the usual prompt and 9 of 10 with the new one.
- **The commit review plugin** looks for security holes only. That is why it finds few of these defects. It stays as a first net.

**What was wrong with the test.**
1. The author of the new prompt knew the defects of four of the changes. On the held-out changes that both ran, it was 6 of 7 against 5 of 7.
2. One run per cell. We do not know how much a reviewer differs from itself.
3. The scorer is from the same family as one of the reviewers. It marked no finding of anyone as wrong, which is good news or a mild judge.
4. No reviewer caught one defect: a shell pipe that hid an exit code and rolled back a good release.

Counts per change and reviewer: [`data/code-review-runs.csv`](data/code-review-runs.csv).

## 2. The same prompt inside an agent persona (2026-12-22)
Three changes, one run each, scored by hand. In a clean headless session with only four tools the prompt found 7 of 8 defects. Pasted into our attacker persona, with all its rules loaded, it found
4 of 8. One run each is weak evidence, but it is why the review runs as its own clean session.

## 3. A third-party review tool (2026-12-22)
`open-code-review` 1.14.14 in its mode that runs on your own Claude Code: 1 of 2 defects where our prompt found 2 of 2, one change. Its value was a file filter and a general checklist. Dropped.
It also updates itself unless `OCR_NO_UPDATE=1` is set. A second plugin could not be tested, because the sandbox blocked its files: untested, not rejected.

## 4. An independent second review of one week's work (2026-12-22 and 23)
- **Question.** Is a second reviewer worth it when the tests are green and the author has already checked the change?
- **Set-up.** The review of section 1 on 21 changes, before each merge. The author was always another session. The author's own tests passed wherever the review mentions them.

| Changes reviewed | With at least one finding | Findings | Critical | High | Medium | Cost, all | Median |
|---|---|---|---|---|---|---|---|
| 21 | 21 | 150 | 22 | 69 | 59 | $13.30 | $0.57 |

- **What they were.** Almost every finding came with an input the reviewer had run ("reproduced"). A few were traced in the code only. We did not re-check all 150 by hand.
- **Repeat offenders.** A script that cleans a stale git lock was reviewed four times and had a critical finding each time. A filter for secrets in free text had findings in three versions. A guard was
  reviewed five times. In all three a different design ended it: never delete the lock, hold back the whole message instead of cutting the secret out of it, and keep the old rules beside the new ones.
- **Doubt.** The severity is the reviewer's own word. The changes were the hard ones of the week (guards, saves, a scanner), not a random sample. A review that always finds something also
  costs time on small points: 59 findings were medium.

Counts per change: [`data/second-reviews.csv`](data/second-reviews.csv).

## 5. The commit review that stopped without a word (2026-12-22)
The commit review plugin allows 20 reviews per hour and session, shared with all subagents. Above that it skips the commit and writes one line to its own log. In one night it skipped four code commits. Two
were reviewed afterwards; nothing was found. We raised the limit to 60 with `MAX_COMMIT_REVIEWS_PER_HOUR`.

## 6. What others measured
- [CRBugBench](https://arxiv.org/abs/2610.13668) (October 2026, 1,800 review tasks): the best agent caught 71.9 percent of the bugs in its first five comments. Prompts that push the reviewer to explore
  gained up to 5.8 percent for 10 percent more cost, the best use of extra money they found. Agents did much worse on complex changes and on private code bases.
- [TDAD](https://arxiv.org/abs/2603.17973) (March 2026, small open models): naming the tests that cover a change cut regressions from 6.08 to 1.82 percent. A general "write tests first" instruction
  raised them to 9.94 percent.
