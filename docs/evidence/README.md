# Tests

Every test behind the [articles](../knowledge/README.md): the question, the set-up, the arms, the sample, the result with its
uncertainty, the cost, the verdict and what was wrong with the test. Raw counts and scores are in `docs/evidence/data/`; private texts,
questions and transcripts are not published. A replaced result stays here and says so.

Read them with three limits in mind. Most tests ran on one person's work. Many are small: a tie means "no difference we could see". And
models change: look at the date.

<!-- list:start (written by tools/build_catalog.py) -->

## Models, effort and routing

- [Claude Haiku 5.5: what the public pages say](haiku-5-5.md): Published scores, prices, effort advice, limits and API changes of Claude Haiku 5.5, the small model, with a tag on every row and what nobody has tested.
- [Tests behind the model and effort choices](model-tests.md): Published cost and score per effort level for Opus 5.6, Sonnet 5.6, Fable 5.2 and GPT-6.x, our blind report-writer test, coding cost per model, and older October tests, with what each cannot show.

## Tokens and cost

- [Tests of ponytail, all rounds](ponytail-tests.md): Six rounds of ponytail tests from single answers to agent sessions on Opus, Sonnet and Fable 5.2 to 5.6, with cost ratios, completeness, how the rules were delivered, and which tests were wrong.
- [Tests of token savings](token-tests.md): What a Claude Code session loads before the first word, tests of shorter skill lists, search agents without rules files, cache lifetimes, idle gaps, reply length and compressors, with counts and p values.

## Search: notes, documents, graphs

- [Tests of knowledge graphs](knowledge-graph-tests.md): Our tests of wikilink neighbours, two-hop questions, title and id links and a prototype graph on synthetic documents, beside the published HippoRAG, GraphRAG and LightRAG results.
- [Tests of notes search](retrieval-tests.md): Every search test on our own Markdown notes (BM25, embeddings, hybrid, reranker, query rewriting, topic pages, split store), with samples, results, cost and what was wrong with each test.
- [Tests of web search](web-search-tests.md): Blind test of seven model and effort settings as web searcher with score, cost, time and errors, three blind comparisons of search engines, parallel queries, and what each research tier cost.

## Memory, saves and compaction

- [Tests of compaction](compaction-tests.md): A 30-day replay of compaction thresholds, recall before and after real compactions, what Claude Code restores by version, and what a compaction costs.
- [Tests of session saves](save-tests.md): What a session save costs, what it loses, eight writer models compared, and a background writer and a gap list that were built, tested and dropped.

## Quality: building, reviewing, testing

- [Tests of code review](code-review-tests.md): Six review set-ups on eleven past changes with known defects, scored blind, with cost, p values, and what an independent second review found in one week.
- [Error audits](error-audits.md): Ten audits of red errors in Claude Code sessions from September to December 2026 - counts by class, which fixes held, which came back, and how the counts mislead.
- [Tests of hooks and guards](hook-and-guard-tests.md): How a command guard was tested - replay of recorded calls, rewrapped rows, planted bugs, time limits, false blocks and five review rounds, in counts only.
- [Tests of long jobs](long-job-tests.md): Seven trial jobs for the mission skill with result, time and cost, a replay that asked how many follow-up messages a loop could save, and the holes that green tests hid.

## Speed

- [Rust port tests: two porting tools head to head, and where a port pays](rust-port-tests.md): Two porting tools (rust-anything and fast-anything) head to head on four programs, three full ports by agents, how good their own checks are, and where a Rust port pays or does not.
- [Speed tests](speed-tests.md): Before and after, sample, proof of equal results and doubts for each speedup of hooks, tests, searches, saves and Rust ports, and for the ideas that failed.

## The machine: Windows, shell, setup, policy

- [Browser, screen and Windows tests](browser-and-screen-tests.md): Our tests of playwright-cli snapshot, find, screenshot and click cost, page waits, agent-browser upgrades, the hidden desktop, fast screen clicks, remote desktops, process start and first file reads on Windows.
- [Tests of the laptop audit script](laptop-audit-tests.md): What was checked on the read-only laptop audit script - no writing command, sizes against a second method, language modes - and which hardware values Windows got wrong on one laptop.
- [Page reader and multi-edit tests](page-reader-tests.md): Tests behind the Rust page reader and the exact multi-edit tool.

## Output: documents, decks, PDF, UI

- [Tests behind the deck and PDF skills](deck-and-pdf-tests.md): What we measured for PowerPoint decks and PDF reports: text-fit estimate against PowerPoint, 43 Office designs, seeded PDF faults, and blind comparisons of old skill, new skill, free design with rules, and no skill.
- [Tests behind the web interface skill](frontend-tests.md): What we measured for the ui-build skill: seeded faults the screenshot checker finds, and one dashboard page built with the old skill, the new skill and no skill.

## Product work: tickets, Claude on the web, business skills

- [Tests behind the ticket skills and the ticket-canvas template](ticket-writing-tests.md): Ticket skills against no skill on invented inputs with two blind judges, in two rounds, plus the checks of the ticket-canvas server.

<!-- list:end -->
