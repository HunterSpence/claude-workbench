---
title: Tests of web search, search agents and search engines
topic: search
summary: Blind test of seven model and effort settings as web searcher with score, cost, time and errors, three blind comparisons of search engines, parallel queries, and what each research tier cost.
status: current
tested: 2026-12-22
applies_to: [claude-code]
---
# Tests of web search

The advice is in [web search and research](../knowledge/web-search-and-research.md).

## 1. Which model and effort searches best (2026-12-22)
**Question:** which agent setting should run a search lane? **Set-up:** three real tasks: Q1 a price table over 14 vendors, Q2 a dated timeline of a public rule, Q3 a list of model releases. Same prompt and tools, each lane alone in its own folder. One blind Opus 5.5 judge per task read all answers, settled every disagreement and re-checked at least 12 claims on primary pages. 0 to 10; correctness 45%, completeness 35%, sources 10%, usable without rework 10%.

| Setting | Q1 | Q2 | Q3 | Average | Cost, all three | Minutes, all three | Confirmed errors |
|---|---|---|---|---|---|---|---|
| Fable 5.2 high | 9.0 | 8.7 | 8.7 | 8.80 | $17.21 | 28 | 3 |
| Opus 5.6 medium | 7.1 | 9.5 | 9.0 | 8.53 | $4.80 | 13 | 3 |
| Opus 5.6 high | 7.4 | 9.4 | 8.8 | 8.53 | $6.15 | 19 | 1 |
| **Opus 5.6 low** | 7.2 | 9.3 | 9.0 | **8.50** | **$4.59** | 14 | 3 |
| Sonnet 5.6 high | 7.8 | 9.4 | 8.1 | 8.43 | $5.22 | 20 | 1 |
| Fable 5.2 low | 6.9 | 8.8 | 8.1 | 7.93 | $9.29 | 17 | 3 |
| Sonnet 5.6 medium | 6.5 | 8.5 | 7.6 | 7.53 | $3.05 | 15 | 4 |

- **8.43 to 8.80 is one tier.** Differences under 0.5 are smaller than one run per cell can separate.
- Why Opus at `low` costs less than Sonnet at `high`: 33 turns against 128. Fewer turns re-read the context less often.
- Fable `high` was clearly best only on the exhaustive price table (9.0 against 7.2), at five times the cost there.
- All three errors of Opus `low` were on that table. It is the weak spot: re-check the rows that decide.
- **Verdict:** Opus 5.6 `low`; Sonnet 5.6 `high` where Opus 5.6 is not allowed. Never Sonnet below `high`.
- **Weak points:** three tasks, one run, one judge, and that judge is an Opus model. `xhigh` was not tested. Published WANDR scores do rise with effort (Opus 5.6: 70.0 at `low`, 72.5 at `high`, at 1.55 times the cost), so very broad collecting may gain from it.

Data: [`search-lanes.json`](data/search-lanes.json).

## 2. Which search engine finds the best pages (three rounds)
**Set-up:** 40 queries in eight kinds, half of them taken from real use, several languages. The top five results of every engine were pooled, the engine names removed, and five graders scored each result 0 to 3 from title, address and snippet. Measure: nDCG@5, with a bootstrap over queries. Two graders on the same item agreed exactly in 80 to 84% and within one point always.

| Engine | 2026-09-30 | 2026-11-01 | 2026-12-22 | Median seconds, last run |
|---|---|---|---|---|
| Keenable | | .618 | **.759** | 0.6 |
| Parallel, advanced | .596 | | **.748** | 0.9 |
| Exa, lite | | .741 | **.711** | 0.5 |
| Parallel, fast | .506 | | **.705** | 0.8 |
| Exa, auto | .663 | .802 | | 2.5 |
| Jina (keyless) | .621 | .672 | not tested, see below | 3.0 |
| Brave | .556 | .622 | | 1.3 |
| Tavily | .522 | | | 2.5 |
| Firecrawl | .539 | | | 1.7 |
| Tinyfish | .546 | .536 | .529 | 2.0 |
| You | .557 | | .529 | 1.1 |
| Nimble | .497 | | | 1.5 |
| Linkup | .415 | | | 2.0 |

- **Compare inside a column only.** The pool changes per round, so the level moves.
- In December the first four tie. Tinyfish and You are really worse (paired bootstrap).
- **Engines change within weeks.** Keenable's score on one non-English kind of query went from .27 to .67 in seven weeks. A ranking older than two months is a guess.
- **One engine is not enough:** in September four engines merged held 72% of all good results, two held 49%.
- **A trap:** Jina scored 0 of 40 in December only because it was in a cool-down after too many requests. We mark it untested, not bad.
- **Weak points:** graded from snippets, not from the pages; Exa's snippets were longer than others; built-in search tools of Claude Code and Codex were not in the comparison.

Data: [`web-search-engines.json`](data/web-search-engines.json).

## 3. Several queries at once
Four searches one after another took 6.6 seconds, in one call with four threads 1.0 to 3.7 seconds. The first measurement said "three times faster" and was wrong: four empty answers from an engine in cool-down. **Check the number of results before you believe a speed-up.**

## 4. What a research tier costs (2026-12-22, list prices)

| Tier | Agents | Cost | How sure |
|---|---|---|---|
| Low | 1 searcher | about $1.50 | from the lanes in section 1 |
| Medium | 3 searchers, 1 writer | about $6.50 | lanes plus one report |
| High | 5 searchers, 1 writer, 2 checkers | about $14 | estimate; the two checks were not measured |
| Extreme, first run | 17 agents | about 6.5 million tokens | one run |

In the extreme run two model families got the deciding question blind to each other. Their estimates were 6% and 30%. Two decision memos then agreed on the same plan, and the attacker still broke both: they shared the same misread input. **Agreement between two answers that share their inputs is not evidence.**

## 5. Reports: does the writer open the sources again?
Tested with the report writers in [model tests, section 5](model-tests.md#5-our-test-who-writes-the-report-2026-12-22). The writer that trusted the findings recommended a sold-out product.

## Older
November, on 5.5: Fable 5.2 `low` was our searcher, because published scores put it ahead of Opus 5.5 and Sonnet 5.5 for less money. Section 1 replaced it.
