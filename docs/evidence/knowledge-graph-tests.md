---
title: Tests of knowledge graphs and link search
topic: search
summary: Our tests of wikilink neighbours, two-hop questions, title and id links and a prototype graph on synthetic documents, beside the published HippoRAG, GraphRAG and LightRAG results.
status: current
tested: 2026-12-22
applies_to: [claude-code, codex]
---
# Tests of knowledge graphs

The decision is in [knowledge graphs](../knowledge/knowledge-graphs.md). Counts are in [`data/knowledge-graph-2hop.json`](data/knowledge-graph-2hop.json); the
kill test can be recomputed from [`data/retrieval-replay-per-question.csv`](data/retrieval-replay-per-question.csv) (what the reader's searches found, per question).

## 1. The kill test: is anything left to find? (2026-12-22)
- **Question.** Could a graph raise the number of right answers on our notes at all?
- **Set-up.** 95 questions that need two to five notes. We counted the needed notes that the reader had already seen with keyword search, grep and read.
- **Result.** 217 of 223. A perfect graph could add 6 notes.
- **Verdict.** HippoRAG 2 was the planned arm. It was **not built**: no extraction, no answers. This is a decision from a ceiling, not a measured loss of the graph.
- **Limit.** It holds for a reader that may search several times. For a reader with one search there is more left to find (14 of 65 questions complete).

## 2. Link neighbours for two-hop questions (2026-11-07)
- **Set-up.** 41 questions whose answer needs two or more notes: 18 dev, 23 confirm. 1,307 notes, 4,734 resolved links. The reader sees the first ten hits plus a block of extra notes.
  Measure: every needed note is visible. The rule was committed before the run: at least 3 more questions than plain hits 11 to 13, at the same size.

| Block added to the first ten hits | Dev, 18 | Confirm, 23 | Confirm rows that show a retired note |
|---|---|---|---|
| Nothing | 9 | 10 | 0 |
| The next 3 hits (control) | 10 | 13 | 3 |
| The next 5 hits | 10 | 15 | 5 |
| Link neighbours of the first 3 hits, by number of links (5 notes) | 9 | 11 | 11 |
| **Hits 11 to 100 that are link neighbours of the first 3** (3 notes) | 10 | **15** | 2 |
| The same plus notes that share a rare id | 10 | 15 | 1 |
| A second keyword search with words of the first hits, no graph | 10 | 14 | 4 |
| The graph arm on a shuffled graph (control) | 9 | 11 | 1 |

- **Verdict.** +2 where +3 was asked: rejected. Printing five more hits does the same without a graph.
- **What was wrong.** 23 questions are few, and the set had been used before to tune the search. The result says "no large gain", not "no gain".

## 3. A block of linked notes, end to end (2026-10-07)
Printing up to five linked notes under the hits made one more confirm question complete; the mark was three. The second note a question needs is mostly not linked from the first.

## 4. Links made by a script from titles and rare ids (2026-12-22)
| Extra notes, ten per question | Recovered of 56 missed notes (as typed) | Of 58 (natural language) |
|---|---|---|
| Notes that name another note's title, or share a rare id | 18 | 22 |
| Simply hits 11 to 20 (control) | 17 | 20 |

No gain over the control. Dropped.

## 5. A graph on made-up documents (2026-10, synthetic prototype)
A synthetic, permission-aware prototype with typed facts taken from systems of record, tested on made-up documents of several departments. Figures are rounded on purpose; each is one party's own run.

| Question | Result |
|---|---|
| Relationship and trace questions, documents with explicit structure (requirement, story, test) | evidence recall about +0.5 against the same system without the graph, interval above zero |
| The same in a domain with little explicit structure | about +0.2, interval includes zero: not shown |
| Public multi-hop sets (2WikiMultiHopQA, MuSiQue, 1,000 questions each), no model-built graph | a tie with plain hybrid search |
| Whole-collection summaries built over everything and shown to everyone | leak: about a quarter of the checks showed content from forbidden documents |

- **What was wrong.** About a dozen questions per arm, and the documents and the answers came from one generator. The public sets carry no typed facts, so the typed walks had nothing to use there.
- Details and lessons: the digests [architecture](../../kb-template/_shared/digests/enterprise-rag-architecture.md),
  [retrieval](../../kb-template/_shared/digests/enterprise-rag-retrieval.md) and [evaluation](../../kb-template/_shared/digests/enterprise-rag-evaluation.md).

## 6. Published results (read 2026-12-23)
**The closest study to a notes folder:** [BM25 Wins at Scale](https://arxiv.org/abs/2607.26497). 1,144 to 511,959 synthetic company documents, 500 questions, one reader (Qwen3.6-27B).
At the smallest size ([csv](data/knowledge-graph-published-1144-docs.csv)):

| System | Model tokens to build | Tokens per question | Score |
|---|---|---|---|
| Agent that reads files, no index | 0 | 226K | 77.4 |
| BM25 | 0 | 5.8K | 74.7 |
| HippoRAG 2 | 7.5M | 6.5K | 66.2 |
| Dense retrieval | embeddings only | 4.9K | 58.1 |
| LightRAG | 34.6M | 8.5K | 48.0 |
| LinearRAG | embeddings only | 5.8K | 46.2 |
| Microsoft GraphRAG, local search | 35.1M | 10.4K | 45.9 |

An agent that searches BM25 several times reached 90.1 against 81.3 for one BM25 search, on 150 of the questions at the same size, and 69.4 against 54.8 at the full size.

**The other side**
- [HippoRAG 2](https://arxiv.org/abs/2502.14802): its authors report a gain over standard RAG on factual, sense-making and associative tasks, and say that earlier graph methods fall well below standard RAG on basic facts.
- [RAGSearch](https://arxiv.org/abs/2604.09666): agents that search several times narrow the gap, but graphs stay ahead on complex multi-hop questions. It compares with dense retrieval, not with BM25.
- [RAG vs. GraphRAG](https://arxiv.org/abs/2502.11371): each has its own strong tasks; combining them helps.
- [GraphRAG-Bench](https://arxiv.org/abs/2506.05690): starts from the finding that GraphRAG often does worse than plain RAG on real tasks.
- [LightRAG](https://arxiv.org/abs/2410.05779): its authors report better accuracy and efficiency than the methods they compared.

The sources disagree. Corpus, reader model and the number of searches decide the winner, so none of them replaces a test on your own questions. Except for the scaling study's table we read the abstracts only.

## 7. Code graph (2026-11-06)
We compared the callers a code graph (tokensave) returned with the real ones. Python: 54 of 54. TypeScript: it misses calls through a namespace (`ns.fn()`), top-level calls, and `await import()`.
Rule: before a rename, a deletion or a changed signature, ask the graph **and** `git grep`, and act on both lists together.
