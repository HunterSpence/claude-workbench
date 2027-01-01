---
title: Notes search and RAG
topic: search
summary: Why we keep keyword search (BM25 in SQLite FTS5) plus grep and read after nothing beat it clearly (embeddings, hybrid search, rerankers, topic pages) on our notes, how the search works inside, how to test your own, and when vectors do pay.
when: You have more notes than fit in a prompt, or someone proposes embeddings.
status: current
tested: 2026-12-22
evidence: docs/evidence/retrieval-tests.md
applies_to: [claude-code, codex]
take: [plugins/workbench-kb/scripts/kb_search.py, plugins/workbench-kb/scripts/kb_index.py, plugins/workbench-kb/scripts/kb_eval.py]
---
# Notes search and RAG

## In short
- For notes that an **agent** reads: Markdown files, one keyword index in SQLite, then grep and read. Nothing we tried beat it clearly. Embeddings found more on questions as spoken (19 better, 4 worse, p .003); they and the hybrid got no answer test.
- Let the agent search **two or three times in the notes' own words**. That closes most of the gap that embeddings are sold for.
- Stale answers come from two notes that disagree, not from ranking. Mark the old line when you write the new one.
- Embeddings are worth testing when people type one question in their own words and get one search. Measure first; [the test](#test-it-on-your-own-notes) costs little.

## What we do and why
Fresh questions, sealed until the end, on 1,541 notes. The agent (Sonnet 5.6, high) could search, grep and read as often as it liked.

| Questions | Right |
|---|---|
| Need two to five notes | 26 of 30 |
| Need one note | 19 of 19 |
| Have no answer in the notes | 10 of 11 said so |

**Finding is not the limit.** The agent surfaced 217 of 223 needed notes. Yet one search typed as a person speaks finds all needed notes for only 14 of 65 questions. The agent rewords, and that does the work.

| What we tried | Result |
|---|---|
| A small reranker (rerank-mini-32m) on the first 30 hits | worse on keyword searches (4 better, 17 worse), 2 s slower |
| Embeddings (EmbeddingGemma 2) fused with keywords | better for one spoken question (19 / 4), no gain on the agent's real searches |
| A ready-made hybrid tool (obsidian-hybrid-search) | no clear gain, 2 to 3 s a search, up to 2 GB of memory for an update |
| A small model rewrites the question | better for spoken questions (23 / 3), about as good as the agent's own first search |
| Topic summary pages written by a model | 28 of 33 against 29, no saving |
| A "now" page and a "log" page per topic | 28 of 33 against 29, no saving |
| More text per hit; a procedure printed under the hits | 27 and 28 of 33 against 29 |
| Search phrases written per note | hit@5 264 of 308 against 263 |
| A knowledge graph | not built: 6 of 223 notes left to find ([why](knowledge-graphs.md)) |

These are ties, not proofs that the others are bad: 33 to 65 questions show large effects only. By our rule a tie goes to the simpler system. All runs, with what was wrong in each: [retrieval tests](../evidence/retrieval-tests.md).

## How it works inside
This describes the search we tested. The kit's `plugins/workbench-kb/scripts/kb_search.py` and `kb_index.py` follow the same design in Python and SQLite only; where weights or
table names differ, [retrieval-eval](../engineering/retrieval-eval.md) and the code are right.

**The index** is one SQLite file outside the notes folder. The files stay the truth; the index can be deleted at any time.

| Table | Holds | Why |
|---|---|---|
| note | path, time, size, content hash, title | knows what changed |
| note text (FTS5) | title, words of the path, headings | a hit in the title is strong evidence |
| chunk (FTS5) | about 1,000 characters each, cut at headings, 150 overlap, with "title > heading" on top; word stems | a long log file competes paragraph by paragraph. History files went from 8 to 15 of 16 found |
| link | every wiki link (double square brackets) outside code, resolved | "what is connected to this", dead-link check |
| meta | schema version, notes root, hash of the index code | a foreign or old index is refused or rebuilt |

**One search**
1. Split the query into words. Drop question words ("how", "what", "the"). In our first test that alone took hit@5 from .74 to .80. If nothing is left, keep them.
2. A pasted path becomes its file name, because notes write short paths.
3. Ask for all words. If fewer than three notes answer, ask for any word.
4. Rank with BM25. Title words count three times, path words twice.
5. Keep **one hit per note**: the best row plus 0.3 of the second best. Otherwise one file fills the page.
6. Scale by the share of query words the note holds.
7. Fuse the note list and the chunk list by rank: `weight / (60 + rank)`. Both lists have a **fixed** length, so asking for more hits never reorders the first ones.
8. Read each hit from disk before printing. If the file moved or no longer holds the text, say so. Line numbers come from the file, never from the index.

**Facts that changed**
- When a fact changes, the old line stays and gets `SUPERSEDED (date): was X, now Y`. Hits on such text are tagged.
- History files and notes that call themselves superseded keep 0.85 of their score. A stronger penalty (0.5) buried answers that exist only in history.
- A small list of facts that changed names the note that owns the live value. When a hit states the old value, the owner is shown above it. In the kit: `_shared/facts.json`.

**Weak match.** If the best score of the first three hits is poor, one line says "weak match: other or narrower words". It marks 95% of searches for things the notes do not hold and 6.5% of good hits.
Set the threshold on your own notes: BM25 scores depend on the store.

**Other languages.** One index works for a second language if notes hold both words for a thing. A question in one language about a note in another found it in 13 of 17 cases. FTS5's stemmer is English; for other languages search the stem or two forms of the word.

**Keeping it fresh.** Only notes whose hash changed are cut again. Links are resolved anew each time, because a new note can repair an old dead link. One transaction, so a reader sees the old index or the new one.
A full rebuild took 36 to 68 s on a busy PC, longer than the time limit of the 5-minute refresh, so search went stale without anyone noticing. That is why every search also compares the folder with the index and warns.

**Speed.** Same output on 434 recorded commands:

| Step | Effect |
|---|---|
| Walk the notes folder in a thread beside the search | the walk was about 100 ms, 40% of a call |
| Sort by score and row number first, read the text only for the rows you print | search stage 97 to 53 ms. `order by bm25() limit N` on wide columns reads the text of every match |
| Import slow modules only where they are used; fold a note once | the rest |
| **Whole command** | median 259 to 178 ms, 95th percentile 366 to 224 ms |

Hold one read transaction over both steps. Without it a refresh between them can hide a note or return a wrong one. A review found that; our tests had not.

## Test it on your own notes
You need an hour and no vectors.
1. **Collect 40 questions** people or sessions really asked. Do not write them from the notes you remember.
2. **Label them without the search:** find the right notes with grep and reading. Look for a later statement of the same fact, too.
3. **Lock half away.** Tune on the other half only.
4. **Write the rule first**, for example: "embeddings go in only if they win with p < .05 on the locked half, and cost under 1 s a search".
5. **Score the search alone:** `kb_eval.py --set <file>` prints hit@1, hit@5 and MRR.
6. **Replay real searches.** Take the searches your agent typed from its session logs and run them on both indexes. If both find the same notes, stop here. It costs nothing.
7. **Only then answers:** one question per session, a grader that does not know the arm, and some answers with known verdicts mixed in.
8. **Read the same questions twice** with the same code. In our runs 14% of verdicts flipped. A gain below that is noise.

The method in full: [`retrieval-eval-method`](../../kb-template/_shared/digests/retrieval-eval-method.md). Floors that guard against regressions: [retrieval-eval](../engineering/retrieval-eval.md).

## When it fits, when it does not
| Your case | Start with |
|---|---|
| Notes with names, versions and ids, read by an agent that may search again | keyword search, grep, read |
| People type one question in their own words | keyword search plus embeddings, fused by rank. Test it |
| Prose documents: policies, plans, mail | the kit's `find`, which has both |
| Question and notes are in different languages | let the agent, or a small model, write the keyword searches: 10 of 12 found, against 3 for keywords as typed and 4 with embeddings |
| Many users with different rights | read the next section first |
| Under about 200,000 tokens in all | put the text in the prompt; Anthropic [recommends that](https://www.anthropic.com/engineering/contextual-retrieval) below this size |

**Evidence that vectors can pay**
- Our own spoken questions: needed notes in the first ten hits .448 to .558.
- Anthropic, on its own test sets: context added to each chunk before embedding and BM25 cut failed searches by 49%, with a reranker by 67% ([source](https://www.anthropic.com/engineering/contextual-retrieval), read 2026-12-23).
- **Against:** on synthetic company documents BM25 beat dense retrieval 74.7 to 58.1 at 1,144 documents and 50.5 to 29.9 at 511,959 ([study](https://arxiv.org/abs/2607.26497)). An agent that repeats the search did better than both.
- A synthetic prototype uses keywords, vectors and typed facts together, for the case where identifiers and spoken questions both occur and readers have different rights ([test](../evidence/knowledge-graph-tests.md)).

## Search for users with different rights
The ideas in short; each digest holds the detail and the sources.
- Work out once what the caller may read, and filter **inside** every query. Never fetch first and filter later: [architecture](../../kb-template/_shared/digests/enterprise-rag-architecture.md).
- Word statistics must come from readable rows only. Otherwise hidden documents move visible scores: [retrieval](../../kb-template/_shared/digests/enterprise-rag-retrieval.md).
- Summaries, merged entities, counts and caches carry rights too: [architecture](../../kb-template/_shared/digests/enterprise-rag-architecture.md).
- Test by building a second store with only what one user may see. Every output must be identical: [evaluation](../../kb-template/_shared/digests/enterprise-rag-evaluation.md).
- Revoked rights, chunking and injected text: [ingestion](../../kb-template/_shared/digests/enterprise-rag-ingestion.md). Traps in databases and search engines: [failure modes](../../kb-template/_shared/digests/enterprise-rag-failure-modes.md).

## Take only this piece
`<KIT>` is the folder of this repository on your machine. Each step is one choice; stop where you like.
1. **Look at what is there.** How do you search notes now? Write down three searches that failed lately.
2. **The free part, no install.** Add two lines to your instructions: "Search the notes two or three times in their own words before you say there is nothing. Open the notes you cite." and
   "When a fact changes, keep the old line and mark it SUPERSEDED with the date and the new value."
3. **The scripts.** Copy `plugins/workbench-kb/scripts/` to a new folder. Do not overwrite a version you changed; compare first with `git diff --no-index <yours> <KIT>/plugins/workbench-kb/scripts`.
4. **Point it at your notes and run it:**
   ```
   set WORKBENCH_KB_ROOT=C:\path\to\notes
   py -3 kb_search.py "three words from a note you know"
   ```
   Expected: that note among the first hits, with file and line. Domains are the top folders that hold a `HOT.md`; a folder without one is a sign that the root is wrong.
5. **Check:** `py -3 kb_health.py` ends without FAIL.
6. **Undo:** delete the copied folder and the index, `workbench/cache/kb-<key>.db` in your Claude config folder. Your notes were only read.

## With GPT / Codex
Same. The scripts need Python only. Put the two lines of step 2 into `AGENTS.md`. All our answer tests used Claude models as readers; we did not repeat them with GPT.

## Tried and dropped
The table above, and:
- **Warning when an id is not found:** marked 3 of 37 unanswerable and 4 of 152 answerable questions.
- **A sweep that marks contradictions in old notes:** stale answers 15 to 11 of 156, under our mark. A check at the moment of writing is the better place ([save system](save-system.md)).
- **Several wordings in every search:** 73 to 76 of 82 found, but five times slower. Useful when the agent asks for it.
- **A vector server for notes:** the same accuracy as keywords, 3.4 GB of memory.

## Known limits
- One owner, one store, notes heavy with ids. An agent as reader, with several searches.
- Not tested: a reader limited to one search, GPT as reader, public benchmarks.
- The limit behind the "weak match" line was set on 36 questions and not checked on held-out ones.
- FTS5 must be in your Python. The kit falls back to a plain scan and says so.

**Sources:** [our tests](../evidence/retrieval-tests.md) · [BM25 Wins at Scale](https://arxiv.org/abs/2607.26497), read 2026-12-23 · [Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval), read 2026-12-23 ·
[SQLite FTS5](https://www.sqlite.org/fts5.html)
