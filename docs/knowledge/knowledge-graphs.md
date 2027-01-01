---
title: Knowledge graphs
topic: search
summary: Why no knowledge graph (GraphRAG, LightRAG, HippoRAG) was installed for our notes, when a graph does pay, a cheap kill test that decides it, and the code graph with its grep rule.
when: Someone proposes a graph. Read it before you build one; most questions do not need it.
status: current
tested: 2026-12-22
evidence: docs/evidence/knowledge-graph-tests.md
applies_to: [claude-code, codex]
take: [plugins/workbench-kb/scripts/kb_index.py, docs/howto/56-do-i-need-a-graph-or-vectors.md]
---
# Knowledge graphs

## In short
- **We installed none for our notes.** The agent already saw 217 of the 223 notes it needed. A perfect graph could add six.
- A graph pays when questions follow **relations you already have in a system** (requirement, story, test, owner), or ask about a **whole collection**.
- Take relations from links, ids and records first. Let a model build a graph only after a test says so: it costs millions of tokens and must be repeated when documents change.
- For source code a graph is useful today. Use it **together with** `git grep`, never alone.

## What we do and why

| Test | Result | Decision |
|---|---|---|
| Notes left to find after search, grep and read | 6 of 223 | HippoRAG 2 not built |
| Link neighbours of the first hits, 23 questions that need two notes | 15 complete, against 13 for three more plain hits; the mark was 16 | rejected |
| Five more plain hits, no graph | 15 as well | cheaper than a graph |
| Up to five linked notes printed under the hits | +1 question, the mark was +3 | rejected |
| Links made by a script from titles and rare ids | 18 of 56 missed notes, against 17 for hits 11 to 20 | rejected |
| Prototype with typed facts, documents with explicit structure | evidence recall about +0.5 on relation questions | keep for that use |
| The same, little explicit structure | about +0.2, may be zero | not shown |
| The same on two public multi-hop sets, no model-built graph | tie with hybrid search | no gain |

"Not built" is a decision from a ceiling. We never measured a full graph on our notes. Samples and limits: [graph tests](../evidence/knowledge-graph-tests.md).

**Published results point both ways.**
- At 1,144 synthetic company documents: BM25 74.7, HippoRAG 2 66.2, LightRAG 48.0, Microsoft GraphRAG 45.9. The last two needed about 35 million tokens to build ([study](https://arxiv.org/abs/2607.26497)).
- Another study finds graphs ahead of dense retrieval on complex multi-hop questions, also when an agent searches several times ([RAGSearch](https://arxiv.org/abs/2604.09666)). It had no BM25 arm.

## How it works inside
**The graph we keep: links in a table.** `kb_index.py` stores every wiki link (a note path in double square brackets) as source, line, target. No model takes part.
- A link resolves by path, by the note's own folder, by file name or title if only one note has it. Links in code are ignored.
- `kb_search.py --related <note> --depth 2` walks it in both directions. `kb_health.py` lists dead links.
- It helps a reader who asks "what belongs to this". It is **not** mixed into the ranking.

**Typed facts for documents.** What worked in the prototype:
1. Fix the schema first: a few kinds of things (requirement, story, test, component) and the relations allowed between them.
2. Fill it from the systems that own the records. A model may only propose further facts, each with a word-for-word quote, hidden until checked.
3. Every generated item keeps the ids of the paragraphs it came from. Tracing is then a join in SQL.
4. Send only relation, trace and count questions to the graph. Everything else goes to search.
5. Walk with recursive SQL. Below roughly 100,000 relations we would not add a graph database (an estimate).
6. Each fact carries the rights of its source. Summaries built over everybody's documents leaked in our test ([architecture](../../kb-template/_shared/digests/enterprise-rag-architecture.md)).

**How the known systems build theirs.** GraphRAG and LightRAG let a model read every chunk and extract entities and relations; GraphRAG also writes a report per cluster. HippoRAG 2 extracts facts and ranks passages by walking from the ones that match the question.

## The kill test: half a day, before anyone builds
1. Collect 40 real questions that need two or more documents. For each, note the documents needed, found by hand.
2. Let your agent answer with what you have, free to search again. Log which documents it saw.
3. **Count needed documents it never saw.** Under 5%: stop. No graph can help; look at reading and at stale text. (5% is our proposal, not a tested limit.)
4. More are missing? Show 5 or 10 more plain hits. If that finds them, do that.
5. Still missing? Check whether a link, an id or a record joins them. If yes, build a table of relations from those.
6. Only then try a model-built graph, on about 50 documents. Compare it with hits 11 to 20 and with a shuffled graph. If the shuffled one is as good, the gain is only more text.
7. Count the build and the rebuild: tokens per document, times how often documents change.

## When it fits, when it does not

| Question | Use |
|---|---|
| "What did we decide about X?" | search |
| "Which tests cover requirement 12, and what breaks if it changes?" | relations table |
| "How many open risks per project?" | a query on the records, not retrieval |
| "What are the main themes in 5,000 reports?" | summaries by cluster (GraphRAG's best case); mind the rights |
| "Which documents belong together?" | links and ids |
| "Who calls this function?" | code graph plus `git grep` |

## Take only this piece
1. **Look:** do your notes or tickets already link to each other? Then you have the graph.
2. **Try the walk:** `py -3 <KIT>/plugins/workbench-kb/scripts/kb_search.py --related <note path>`. Expected: linked notes, each with the reason.
3. **Run the kill test** on your own questions. Steps with commands: [guide 56](../howto/56-do-i-need-a-graph-or-vectors.md).
4. **Tickets and stories:** copy the rule "every generated item carries its source paragraph ids". It needs no tool.
5. **Undo:** nothing was installed. Delete the index file if you want.

## Code graph
A code graph (tokensave, optional in the kit) answers "who calls this" from a local index, so a session reads less code.
- We checked it against the real callers: Python 54 of 54. TypeScript misses `ns.fn()`, top-level calls and `await import()`. An index can also lag, and it sees the main checkout, not your worktree.
- **The rule:** before a rename, a deletion or a changed signature, ask the graph **and** run `git grep -n "<name>"`. Act on both lists together. An empty answer proves nothing.
- Never use a code graph for Markdown, and leave its hook installer alone. Setup and warnings: [knowledge-layer](../../kb-template/_shared/digests/knowledge-layer.md).

## With GPT / Codex
Same. The scripts need Python; the code graph is an MCP server and works in both. Our answer tests used Claude models only.

## Tried and dropped
The rejected rows above, and **links written by a model**: not tried by us. In a vendor's test they added nothing over links by title ([memory-bench](https://github.com/iwe-org/memory-bench), as summarised in our research notes of 2026-12-22).

## Known limits
- 23 questions in the link test, and the set had been used before. It can hide a small gain.
- The prototype ran on made-up documents, with questions from the same generator. Its numbers are rounded on purpose.
- A reader with a single search was not tested.

**Sources** (abstracts and one results table, read 2026-12-23): [BM25 Wins at Scale](https://arxiv.org/abs/2607.26497) · [HippoRAG 2](https://arxiv.org/abs/2502.14802) · [RAG vs. GraphRAG](https://arxiv.org/abs/2502.11371) ·
[GraphRAG-Bench](https://arxiv.org/abs/2506.05690) · [RAGSearch](https://arxiv.org/abs/2604.09666) · [LightRAG](https://arxiv.org/abs/2410.05779). GraphRAG's own paper: [2404.16130](https://arxiv.org/abs/2404.16130), read 2026-10-17.
