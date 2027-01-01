---
title: Tests of notes search, September to December 2026
topic: search
summary: Every search test on our own Markdown notes (BM25, embeddings, hybrid, reranker, query rewriting, topic pages, split store), with samples, results, cost and what was wrong with each test.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Tests of notes search

The decision that follows from these tests is in [notes search and RAG](../knowledge/notes-search-and-rag.md). This page holds the runs.
Counts and scores are in [`data/`](data/); questions, notes and answers are private and are not published.

**One store, one owner.** All tests ran on one person's knowledge base: 1,541 Markdown notes, 27.9 MB, 39,286 chunks in December
(1,116 notes and 24,965 chunks in October). It is full of names, versions and ids, and it is read by agents. Prose read by people can behave differently.

**Terms.** *hit@5*: the right note is among the first five hits. *MRR*: mean of 1 / rank. *Top 10*: share of all needed notes that are
among the first ten hits. *Dev*: questions we may tune on. *Sealed*: questions not opened until the end. Intervals are 95% Wilson intervals.
*p* is an exact McNemar or sign test on the same questions.

## 1. Head-to-head, 2026-12-22 (the current result)
**Question.** Does any other search system give an agent more right answers than keyword search plus grep and read?

**Set-up**
- 206 new questions: 130 need two to five notes, 32 need one, 23 are asked in another language than the notes, 21 have no answer in the notes. Half dev, half sealed.
- Sonnet 5.6 wrote them from groups of notes picked by title only, so no search system had a hand in the choice. Opus 5.6 checked the labels.
- Reader: Sonnet 5.6, high effort, one question per session, free to search again, grep and read. Grader: Opus 5.6, high effort, not told the arm.
- Rule written before the runs: a tie goes to the simpler system. Shipping needs p < .05 on the sealed half.

**Today's search, sealed half**

| Kind | Right | Interval | Cost | Time | Tool calls |
|---|---|---|---|---|---|
| Two to five notes | 26 / 30 | .70 to .95 | $0.143 | 28 s | 12.1 |
| One note | 19 / 19 | .83 to 1.00 | $0.071 | 17 s | 6.1 |
| Another language | 10 / 11 | .62 to .98 | $0.098 | 20 s | 7.1 |
| No answer in the notes | 10 / 11 said so | .62 to .98 | $0.091 | 21 s | 8.2 |

The one flagged "invented" answer quotes a price that a note does hold, so we dispute that label. On the dev half: 58 of 65 multi-note questions.

**Finding notes, dev half, 65 multi-note questions, 154 needed notes** (top 10; data: [`retrieval-arms-top-n.json`](data/retrieval-arms-top-n.json))

| Arm | As a person speaks | As keywords | Better / worse (spoken) | Better / worse (keywords) | Typical time |
|---|---|---|---|---|---|
| **Keyword search (today)** | .448 | .753 | | | 0.16 s |
| rerank-mini-32m alone, on the first 30 hits | .422 | .649 | 10 / 14 | 4 / 17, p .007 | 1.9 s |
| The same, blended with today's order | .468 | .766 | 8 / 5 | 6 / 4 | 1.9 s |
| EmbeddingGemma 2 fused, weight 1 | .506 | .773 | 12 / 4, p .08 | 7 / 4 | 0.23 s |
| EmbeddingGemma 2 fused, weight 3 | .558 | .779 | 19 / 4, p .003 | 11 / 8 | 0.21 s |
| obsidian-hybrid-search 0.17.11 | .455 | .786 | 13 / 13 | 13 / 9 | 2.0 s |
| Haiku 5.5 rewrites the question into three keyword searches | .597 | not applied | 23 / 3, p < .001 | | 0.5 s plus the model call |
| Rewrite plus embeddings | .604 | | 26 / 3, p < .001 | | 0.6 s plus the model call |

On 12 dev questions in another language, as spoken, the right notes were in the top 10 for 3 with today's search, 4 with embeddings (weight 3) and 10 with the rewrite.

**Then the decisive check: the reader's own searches.** We took the 271 searches the reader had really run on 95 multi-note questions and
replayed them on each index. No model call is needed for this.

| Index | Needed notes found, of 223 | Better / worse than today |
|---|---|---|
| Keyword search (today) | .933 | |
| Embeddings, weight 1 / weight 3 | .924 / .933 | 0 / 2 and 3 / 3 |
| Ready-made hybrid | .951 | 7 / 3, p .34 |

With grep and read as well, the reader surfaced **217 of 223** needed notes. One search typed as a person speaks has every needed note in its top
10 for only 14 of 65 questions; the reader closes that gap by searching again in other words.

**Answers, same 33 dev questions, today 29 right**

| Arm | Right | Won / lost | Cost against today |
|---|---|---|---|
| Wide output: more text for the first four hits | 27 | 0 / 2 | -3% (-10 to +4) |
| Topic summary pages written by Haiku | 28 | 0 / 1 | +4% (-2 to +11) |
| Split store: a "now" page and a "log" page per topic | 28 | 1 / 2 | +3% (-5 to +11) |
| A four-step procedure printed under the hits | 28 | 0 / 1 | +7% (0 to +14) |

For the split store a script moved lines that Haiku had only numbered: 761 notes, 54,152 text blocks compared, 0 lost, 8% of the lines moved, 13% could
not be classified.

**Cost of the round:** $66.55 at list price. **Verdict:** a tie, so nothing changed.

**What was wrong with the test**
- The harness refused compound shell commands. 90 of 353 search calls returned an error and were repeated. Every arm had the same fault, so the
  comparisons stand, but calls, cost and seconds are too high for all of them.
- 33 pairs show large effects only. 65 pairs would show about 12 to 15 points.
- Embeddings and the hybrid tool passed the first mark (finding notes) and then got no answer test, because the reader already reached nearly every
  note. A reader allowed only one search was not tested. That is where they could help.
- Seven dev errors, read by hand: in about four the reader's answer was newer than the label.
- Nothing was run on a public benchmark, and our search was not run on theirs.

## 2. Older questions, new reader, 2026-12-22
**Question.** In October, questions that need two notes looked like the weak spot. Is that still so? 70 of those questions, same notes, same search.

| Step | Right of 70 | Won / lost against the row above |
|---|---|---|
| October's answers, graded again by today's grader | 35 | |
| Sonnet 5.6 under October's rules (3 searches, no grep), one question per session | 58 | 27 / 4, p < .0001 |
| The same with grep and read | 62 | 5 / 1, p .22: unresolved |
| Prompt that names only the search tool | 58 | against the second row 5 / 5 |

- 140 of 145 needed notes surfaced and 126 were opened. Six of the eight wrong answers had every needed note open. Reading, not search, is what is left.
- Guards: one-note questions 27 of 30, no real invention in 20 unanswerable ones, 3 stale answers in 100.
- The first step changes three things at once (newer model, one question per session instead of about 40, the whole answer graded). It does not prove the model alone did it.
- The grader was first shown only the last block of each answer and passed 14 of 22; shown the whole answer, 17 of 22. We fixed that and graded again.

**Index columns, no model at query time, 308 questions, hit@5** (today 263; the mark was .92)

| Tried | hit@5 |
|---|---|
| Title, headings and path as an extra row per note | 263 |
| Three search phrases per note, written by Haiku | 264 |
| The same phrases as their own ranked list, three weights | 262 to 264 |

Not run: a printed line "search again and open the notes". Untested, not rejected.

## 3. Speed, 2026-12-22
180 paired calls of the command on a quiet PC; 434 recorded command lines gave the same output, warnings and exit code; three planted bugs were caught.

| | Median | 95th percentile |
|---|---|---|
| Before | 259 ms | 366 ms |
| After | 178 ms | 224 ms |
| Old against old (noise) | 1 ms | |

A second model reviewed it afterwards and found that one search could read two states of the index while a refresh wrote to it. Fixed with one read transaction.
The "same output" test could not see that, because nothing wrote during the test.

## 4. First blind run on real searches, 2026-10-07
200 cases: 170 real searches from our logs and 30 written near-misses. 152 answerable, 37 not, 11 left out. Labels were made with grep and reading, never
with the search. Reader: Sonnet 5.5, three searches at most, no grep.

| Measure | Result |
|---|---|
| hit@5 as typed | .829 (.761 to .881); fresh second sample .871 (.809 to .915) |
| Right answers | 108 / 152 = .711 |
| Invented answers on unanswerable questions | 0 / 37 |
| Stale answers | 15 / 145 |
| Verdicts that flip when the same questions are read again | 13 / 92 = 14% |

Two builds were tried and failed the marks set before: note dates and superseded pointers on each hit (stale 6 against 7 and 4), and a block of linked notes
([knowledge graph tests](knowledge-graph-tests.md)).

**Contradiction sweep, 170 new questions.** Agents marked statements that a newer note had replaced. Stale answers fell from 15 to 11 of 156; the mark was a drop of
more than 6. Right answers 118 to 115. **Failed as a recurring job.** The marks stayed.
Lesson: a stale answer comes from two notes that disagree with neither marked. No ranking change repairs that.

**Replaced:** the answer rates of this section are of an older reader. Use section 1.

## 5. Chunk index, 2026-10-04
Adding a second index over chunks to the note-level one, fused by reciprocal rank:
- held-out set: hit@5 100 to 110 of 130 (+.077, interval +.023 to +.138); long history files 8 to 15 of 16;
- two fresh blind sets, 147 and 166 questions: +.027 (0 to +.061) and +.030 (-.012 to +.072). **The mark set before (+.05, interval above zero) failed.**
- It shipped all the same, because all nine sets were level or better and the history files became findable. This is a deviation from our own rule, so it is written here.

## 6. Embeddings retired, 2026-09-26 to 2026-10-01
46 known-answer questions, hit@1 / hit@5 / MRR:

| System | Result | Typical time |
|---|---|---|
| Keyword search, before | .57 / .74 / .64 | 85 ms |
| Keyword search, question words dropped and one hit per note | .65 / .80 / .72 | 34 ms |
| Hybrid of a notes server, after fixes and with a reranker | .70 / .89 / .78 | 1.5 s |
| Its vector search alone | .72 / .91 / .80 | |
| Keyword search, 2026-10-01 | .70 / .91 / .79 | 51 ms |
| The same with a vector fallback, 2026-10-01 | .70 / .91 / .79 | 95th percentile 3.1 s against 68 ms |

The vector server held 3.4 GB of memory. Same accuracy, so it went. 46 questions are few: this set alone would not have been enough.

## 7. Small deterministic tests
- **Several wordings in one call, 2026-11-07:** 82 held-out questions, hit@5 73 to 76, 3 gained and 0 lost; with the wordings shuffled between questions 61. The 95th percentile rose
  from 160 to 848 ms. Kept as an option the caller uses, not a default.
- **Weak-match flag, 2026-11-06:** the best score of the first three hits separates right from wrong hits (area under the curve .979). At the chosen threshold it marks 95% of searches about things the
  notes do not hold, 15% of misses and 6.5% of good hits.
- **Id not found as a warning, 2026-10-07:** marked 3 of 37 unanswerable and 4 of 152 answerable questions. Dropped.
- **A pasted path keeps only its file name, 2026-10-07:** 11 to 19 of 19 fresh path searches found their note.
- **Question in another language, English note, 2026-10-04:** 13 of 17. **Word stems for that language, 2026-11-01:** no change on three sets, but none of them held such a question, so it is untested. It is not live.

## Data
[`retrieval-answers.json`](data/retrieval-answers.json) · [`retrieval-arms-top-n.json`](data/retrieval-arms-top-n.json) · [`retrieval-deterministic-runs.json`](data/retrieval-deterministic-runs.json)

**One row per question**, new in 0.5.0, so that you can compute your own statistics. Questions are numbered; their text, the notes and the answers stay private.

| File | Rows | Columns |
|---|---|---|
| [`retrieval-per-question.csv`](data/retrieval-per-question.csv) | 1,800: 90 questions, 10 arms, 2 wordings | kind, half, notes needed, arm, wording, ranks of the needed notes in the first 20 hits (empty = none), seconds. Arm names: `arms` in `retrieval-arms-top-n.json`. The table in section 1 uses the 65 rows per arm with `several_notes` and `dev` |
| [`retrieval-replay-per-question.csv`](data/retrieval-replay-per-question.csv) | 380: 95 questions, 4 indexes | notes needed, and how many of them the reader's own searches found on that index |
| [`retrieval-index-columns-per-question.csv`](data/retrieval-index-columns-per-question.csv) | 1,854: 309 questions, 3 arms, 2 wordings | best rank of a right note in the first 10 hits (section 2) |

**Run it on your own notes.** The kit holds everything that is needed without a download: the search (`plugins/workbench-kb/scripts/kb_search.py`), the measuring script
(`kb_eval.py`), 5 question sets for the shipped digests (`plugins/workbench-kb/tests/seed_questions*.json`), a made-up document set with known answers for `find`
(`plugins/workbench-core/skills/find/scripts/golden/`), and the model for search by meaning (`models/find-embedding-model.zip`).
