# Articles

One article per topic, and one home per fact. Each has the same parts: the decision first, what we do and why with the numbers, how it
works inside, when it fits and when it does not, how to take only that piece and undo it, what differs with GPT and Codex, what we tried
and dropped, limits and sources. The tests behind them are in [docs/evidence](../evidence/README.md).

<!-- list:start (written by tools/build_catalog.py) -->

## Models, effort and routing

- [Models and effort](models-and-effort.md) (tested 2026-12-23): Which Claude or GPT model to use for which kind of work, at which effort level, what each costs, how to pin models when a company blocks Opus 5.6, what breaks in API code, refusals and fallback.

## Tokens and cost

- [Ponytail, less code for coding agents](ponytail.md) (tested 2026-12-22): What the ponytail coding rules save on Opus and Sonnet 5.6, why rules in the system prompt plus a code map beat a hook, how to switch it on per agent, plugin and matcher settings, levels and limits.
- [Reading pages and editing files](reading-pages-and-editing-files.md) (tested 2026-12-23): How we read web pages, saved HTML and PDFs for few tokens (a Rust page reader that returns only the matching passages) and make many exact edits in one call (multi-edit), with design, safety, tests and savings.
- [Token savings](token-savings.md) (tested 2026-12-23): Every way we found to cut the tokens and cost of Claude Code or Codex, ranked by measured gain, with settings, prompt cache rules, skill list budget, tools we rejected and how to measure your own.

## Search: notes, documents, graphs

- [Knowledge graphs](knowledge-graphs.md) (tested 2026-12-22): Why no knowledge graph (GraphRAG, LightRAG, HippoRAG) was installed for our notes, when a graph does pay, a cheap kill test that decides it, and the code graph with its grep rule.
- [Notes search and RAG](notes-search-and-rag.md) (tested 2026-12-22): Why we keep keyword search (BM25 in SQLite FTS5) plus grep and read after nothing beat it clearly (embeddings, hybrid search, rerankers, topic pages) on our notes, how the search works inside, how to test your own, and when ...
- [Web search and research](web-search-and-research.md) (tested 2026-12-22): Which model and effort searches the web best and what it costs, research tiers low, medium, high and extreme, how to brief a search agent, comparing search engines blind, and errors we caught.

## Memory, saves and compaction

- [Compaction](compaction.md) (tested 2026-12-22): What a context compaction keeps and loses in Claude Code and Codex, what it costs, when it should run (autoCompactWindow), what to write down before it, and how to test your own setting.
- [The save system](save-system.md) (tested 2026-12-22): How a session saves what it learned into Markdown notes (journal, one writer with 3-way merge, the user's words verbatim, caps, credential scan, background push), what it costs, what it loses, and what we dropped.

## Quality: building, reviewing, testing

- [Let a model review code, the way we tested it](code-review.md) (tested 2026-12-22): A tested code review prompt that makes the reviewer run the changed code - 13 of 15 known defects at $0.58 against 11 of 15 at $1.21 - with rounds, second reviewers, risk levels and limits.
- [Turn repeated errors into fixes that hold](errors-and-learning-loop.md) (tested 2026-12-22): A learning loop for Claude Code errors - capture each failed call, classify by cause, put the fix in a hook, a rule or a note, log it, and measure what comes back - with counts from nine audits.
- [Build a hook that guards something](hooks-and-guards.md) (tested 2026-12-22): Design lessons for Claude Code hooks that block or rewrite commands - add rules beside old ones, replay recorded commands, count lost refusals, set time limits, fail open or closed, avoid false blocks, review twice.
- [Hand over a whole job and get a checked result](long-jobs.md) (tested 2026-12-25): How to let Claude Code finish a whole job alone (autonomous loop, /goal, a lead with workers and a reviewer) when a script and not the agent decides that it is done - design, limits, test runs, cost, and when a plain question is ...
- [Work with subagents](subagents.md) (tested 2026-12-22): When to start subagents, how to write a worker prompt with a STOP rule and a return contract, lanes with their own folders, build - attack - verify rounds, memory and rate limits on one PC, and what goes wrong.
- [Test a tool, a prompt or a model so that the result means something](testing-method.md) (tested 2026-12-22): How to test and how to test the test - published evidence first, positive control, shuffled control, blind judges and their bias, noise floor and ties, held-out and sealed sets, pre-registration - with our own invalid tests as ...

## Speed

- [Make a slow thing fast, with proof](speed.md) (tested 2026-12-22): How to speed up hooks, scripts, tests, searches and agent work - split the wall clock, fix the biggest share, prove equal results - with every speedup we measured, what we rejected, and when a Rust port pays.

## The machine: Windows, shell, setup, policy

- [Browser automation](browser-automation.md) (tested 2026-12-23): Which browser tool to use when (fetch, playwright-cli, Playwright MCP, Claude in Chrome, Edge on a company PC), why headless, element references, find instead of snapshot, waits on conditions, sessions, tests, tokens, safety.
- [Fast screen control on Windows](fast-screen-control.md) (tested 2026-12-23): How fast computer use is built on Windows (one look, many actions per call, native SendInput, UI Automation names, measured times), the safety gates it needs and the ones we got wrong, why the kit ships a look-only tool, and ...
- [Keep an agent setup current and healthy](infrastructure-upkeep.md) (tested 2026-12-22): Upkeep of a Claude Code or Codex setup - desired versions, inventory, one status command, nightly regression suite, red list, verdict ledger, weekly tool radar and an upgrade gate - and a small version for one laptop.
- [Audit a Windows laptop, disk and hardware, without changing it](laptop-audit.md) (tested 2026-12-23): Read-only audit of a Windows laptop - what fills the disk, which caches are safe to clear, proof of a backup copy by checksum, RAM type, slots and channels, SSD, free M.2 slot, battery - with one script and the values Windows ...
- [WSL and Windows](wsl-and-windows.md) (tested 2026-12-23): Native Windows or WSL2 for Claude Code and Codex, with numbers; .wslconfig and wsl.conf; company proxy, TLS inspection and VPN; what needs IT

## Output: documents, decks, PDF, UI

- [Web interfaces](frontend-design.md) (tested 2026-12-23): How we build and review a web UI (frontend, dashboard, page, design system, brand spec, dark mode) with a token plan, twenty rules and a screenshot loop that checks accessibility, overflow and focus at four widths.
- [PDF reports](pdf-reports.md) (tested 2026-12-23): How we make and check a PDF report from HTML and print CSS with Edge headless (print-to-pdf, bookmarks, page numbers, tagged), with Typst as the way out, and which silent failures the checker catches.
- [PowerPoint decks](powerpoint-decks.md) (tested 2026-12-23): How we build and check a PowerPoint deck (pptx, slides, presentation) from a company template with python-pptx, native charts, a defect checker and a look at every rendered slide.

## Product work: tickets, Claude on the web, business skills

- [What works where on Claude web, desktop, Cowork, Claude Code and ChatGPT](claude-web-plugins-and-connectors.md) (tested 2026-12-23): What a skill, plugin, connector, MCP App and artifact can and cannot do on each surface, which admin switches they need, how to roll one plugin out to a company, and how to test it.
- [Turning notes, calls, pages and designs into good Jira tickets](jira-confluence-ticket-canvas.md) (tested 2026-12-23): How to build a ticket assistant for product managers with skills, Atlassian's MCP server, a small MCP server of your own and a canvas (MCP App), with ADF, field mapping, limits, confirmation, prompt injection, duplicates, audit ...

## This repository, and Claude with GPT

- [Claude and GPT from one source](claude-and-gpt.md) (tested 2026-12-23): How to use one set of skills, instructions, agents, hooks and MCP servers in Claude Code, Codex, Claude on the web and ChatGPT, what each of them loads and from where, what does not carry over, and how this repository is packaged ...
- [Build and keep a good repository, for people and agents](github-repos.md) (tested 2026-12-23): Checklists for a one-person repository, a kit that others copy from, and private repositories - README, AGENTS.md and CLAUDE.md, manifests, tests, protection, secrets - with the measured evidence and what is noise.
- [Make the kit your own](make-it-your-own.md) (tested 2027-01-01): How a machine with its own setup audits this repository and builds its own version - one command that compares everything, four ways to use a piece (read, adapt, take, skip), and per piece what you may change freely and what has ...

<!-- list:end -->
