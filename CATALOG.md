# Catalog

<!-- Written by tools/build_catalog.py from the files themselves. Do not edit: change the file, then run it again. -->

Everything in this repository (version 0.5.0): 29 articles, 21 test results, 50 skills, 12 agents, 12 hooks, 18 tools, 16 rules, 1 output styles, 3 templates, 1 fixes, 14 single files, 54 task guides, 22 reference pages. Nothing here installs itself. Read an article, compare it with what you have, and take one piece or nothing: [UPDATE.md](UPDATE.md) says how.

**Always-on cost** is an estimate (characters / 4) of the tokens a piece adds to every session once it is installed. `0` means it is read or run only when needed. `catalog.json` has the same list with every file and its SHA-256.

Topics: [Models, effort and routing](#models-effort-and-routing) · [Tokens and cost](#tokens-and-cost) · [Search: notes, documents, graphs](#search-notes-documents-graphs) · [Memory, saves and compaction](#memory-saves-and-compaction) · [Quality: building, reviewing, testing](#quality-building-reviewing-testing) · [Speed](#speed) · [The machine: Windows, shell, setup, policy](#the-machine-windows-shell-setup-policy) · [Output: documents, decks, PDF, UI](#output-documents-decks-pdf-ui) · [Product work: tickets, Claude on the web, business skills](#product-work-tickets-claude-on-the-web-business-skills) · [This repository, and Claude with GPT](#this-repository-and-claude-with-gpt)

## Models, effort and routing

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Models and effort](docs/knowledge/models-and-effort.md) | Which Claude or GPT model to use for which kind of work, at which effort level, what each costs, how to pin models when a company blocks Opus 5.6, what breaks in API code, refusals and fallback. | Before you pin a model or an effort level, and when your company allows only some models. | [tests](docs/evidence/model-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Claude Haiku 5.5: what the public pages say](docs/evidence/haiku-5-5.md) | Published scores, prices, effort advice, limits and API changes of Claude Haiku 5.5, the small model, with a tag on every row and what nobody has tested. | - | - | 0 | 1 |
| [Tests behind the model and effort choices](docs/evidence/model-tests.md) | Published cost and score per effort level for Opus 5.6, Sonnet 5.6, Fable 5.2 and GPT-6.x, our blind report-writer test, coding cost per model, and older October tests, with what each cannot show. | - | - | 0 | 5 |

### Tools

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [lane-cost](tools/lane-cost/README.md) | Adds up what each subagent of a Claude Code session cost, from the usage fields of its transcript: model, tokens and list price per agent. It reads no message text. Use it to check which model really ran, and what a fan-out cost. | - | [tests](docs/evidence/model-tests.md) | 0 | 3 |
| [model-sweep](tools/model-sweep/README.md) | A gate for "no repository still names the model id we are retiring". | - | - | 0 | 4 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Model policy](instructions/rules/model-policy.md) | model, fallbackModel, modelSettings and the subagent-model variable are user settings (settings/SETTINGS.md); a persona names a family (opus, sonnet) and an effort in its frontmatter. | Loaded in every session | - | 918 | 1 |
| [Model profiles: what degrades at each tier, and what buys it back (read on demand)](instructions/rules/model-profiles.md) | Read this when you route a task or write a prompt for a worker. Routing (task type, persona, model, effort) is owned by docs/model-routing.md and the rules in rules/model-policy.md | Read on demand | - | 0 | 1 |

**Task guides:** [Hand work to subagents and pick the model](docs/howto/09-spawn-subagents-and-pick-models.md) · [Sweep your repositories for a retiring model id](docs/howto/49-sweep-repositories-for-a-retiring-model-id.md)

**Reference pages:** [Model routing](docs/model-routing.md) · [Model ids and prices (generated)](docs/models.md) · [How the routing table is built, and how to rebuild it](docs/engineering/routing-method.md)

## Tokens and cost

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Ponytail, less code for coding agents](docs/knowledge/ponytail.md) | What the ponytail coding rules save on Opus and Sonnet 5.6, why rules in the system prompt plus a code map beat a hook, how to switch it on per agent, plugin and matcher settings, levels and limits. | Agents write your features and fixes and add more than you asked for. Not for documents or explanations. | [tests](docs/evidence/ponytail-tests.md) | 0 | 1 |
| [Reading pages and editing files](docs/knowledge/reading-pages-and-editing-files.md) | How we read web pages, saved HTML and PDFs for few tokens (a Rust page reader that returns only the matching passages) and make many exact edits in one call (multi-edit), with design, safety, tests and savings. | You need exact words from many pages, or make five or more edits at once. | [tests](docs/evidence/page-reader-tests.md) | 0 | 1 |
| [Token savings](docs/knowledge/token-savings.md) | Every way we found to cut the tokens and cost of Claude Code or Codex, ranked by measured gain, with settings, prompt cache rules, skill list budget, tools we rejected and how to measure your own. | You hit usage limits or pay per token. Short sessions gain little. | [tests](docs/evidence/token-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests of ponytail, all rounds](docs/evidence/ponytail-tests.md) | Six rounds of ponytail tests from single answers to agent sessions on Opus, Sonnet and Fable 5.2 to 5.6, with cost ratios, completeness, how the rules were delivered, and which tests were wrong. | - | - | 0 | 5 |
| [Tests of token savings](docs/evidence/token-tests.md) | What a Claude Code session loads before the first word, tests of shorter skill lists, search agents without rules files, cache lifetimes, idle gaps, reply length and compressors, with counts and p values. | - | - | 0 | 2 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [batch-review](extras/skills/batch-review/SKILL.md) | Reviews, judging or bulk passes via the Message Batches API at half price; needs an organisation API key. | - | - | 0 | 5 |
| [ponytail](plugins/workbench-core/skills/ponytail/SKILL.md) | Lazy senior dev mode: simplest code that works, YAGNI, stdlib and native first; also reviews code for over-engineering and lists deferred shortcuts. | Use when writing, fixing, refactoring or reviewing code, or for "is this over-engineered", "what can we delete", "ponytail debt". | [tests](docs/evidence/ponytail-tests.md) | 77 | 2 |

### Hooks

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [auto_invoke](plugins/workbench-core/scripts/auto_invoke.py) | Auto-invoke: nudge the kit's skills at the moments people forget them. | Runs at UserPromptSubmit | [tests](docs/evidence/ponytail-tests.md) | 0 | 6 |
| [ponytail_auto](plugins/workbench-core/scripts/ponytail_auto.py) | Auto-ponytail: put the ponytail rules into a session once, when build work starts, so nobody has to type /ponytail. | Runs at SessionStart, UserPromptSubmit, PostToolUse, SubagentStart | [tests](docs/evidence/ponytail-tests.md) | 0 | 5 |
| [read_flood](plugins/workbench-core/scripts/read_flood.py) | PreToolUse(Read): stop reads that flood the context or always fail. | Runs at PreToolUse | - | 0 | 3 |

### Tools

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [multi-edit](tools/multi-edit/README.md) | Many exact text edits in one shell call, in one file or several, all or nothing. It replaces the small open, replace, write scripts an agent otherwise writes by hand. Python 3.10+, standard library only. | - | [tests](docs/evidence/page-reader-tests.md) | 0 | 3 |
| [page-reader](tools/page-reader/README.md) | page reads web pages, saved HTML and PDFs as text, or prints only the passages that match a pattern. Source only: no built program is shipped. | - | [tests](docs/evidence/page-reader-tests.md) | 0 | 8 |
| [skill-bench](tools/skill-bench/README.md) | Measures what a skill costs and whether it was really applied, on neutral tasks, on any route that has the claude command. | - | - | 0 | 9 |
| [token-split](tools/token-split/README.md) | Shows where the spend in your own Claude Code sessions goes: uncached input, cache writes, cache reads, thinking, prose and tool-call arguments. | - | [tests](docs/evidence/token-tests.md) | 0 | 3 |

### Output styles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Brief](extras/output-styles/brief.md) | Short replies - length follows what the reader must decide or do, not how much work was done | Switch it on with /config; the cost applies only while it is on | [tests](docs/evidence/token-tests.md) | 431 | 1 |

**Task guides:** [Keep token use low](docs/howto/11-keep-token-use-low.md)

**Reference pages:** [Token diet (moved)](docs/token-diet.md)

## Search: notes, documents, graphs

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Knowledge graphs](docs/knowledge/knowledge-graphs.md) | Why no knowledge graph (GraphRAG, LightRAG, HippoRAG) was installed for our notes, when a graph does pay, a cheap kill test that decides it, and the code graph with its grep rule. | Someone proposes a graph. Read it before you build one; most questions do not need it. | [tests](docs/evidence/knowledge-graph-tests.md) | 0 | 1 |
| [Notes search and RAG](docs/knowledge/notes-search-and-rag.md) | Why we keep keyword search (BM25 in SQLite FTS5) plus grep and read after nothing beat it clearly (embeddings, hybrid search, rerankers, topic pages) on our notes, how the search works inside, how to test your own, and when ... | You have more notes than fit in a prompt, or someone proposes embeddings. | [tests](docs/evidence/retrieval-tests.md) | 0 | 1 |
| [Web search and research](docs/knowledge/web-search-and-research.md) | Which model and effort searches the web best and what it costs, research tiers low, medium, high and extreme, how to brief a search agent, comparing search engines blind, and errors we caught. | A question needs several web sources. Not for one fact. | [tests](docs/evidence/web-search-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests of knowledge graphs](docs/evidence/knowledge-graph-tests.md) | Our tests of wikilink neighbours, two-hop questions, title and id links and a prototype graph on synthetic documents, beside the published HippoRAG, GraphRAG and LightRAG results. | - | - | 0 | 4 |
| [Tests of notes search](docs/evidence/retrieval-tests.md) | Every search test on our own Markdown notes (BM25, embeddings, hybrid, reranker, query rewriting, topic pages, split store), with samples, results, cost and what was wrong with each test. | - | - | 0 | 7 |
| [Tests of web search](docs/evidence/web-search-tests.md) | Blind test of seven model and effort settings as web searcher with score, cost, time and errors, three blind comparisons of search engines, parallel queries, and what each research tier cost. | - | - | 0 | 3 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [capture](plugins/workbench-capture/skills/capture/SKILL.md) | Read-only capture of work pages and shared files into the local knowledge layer - intranet pages through a dedicated signed-in Edge profile, listed OneDrive files from the sync folder. | - | - | 0 | 15 |
| [ctx-agent-history-search](extras/skills/ctx-agent-history-search/SKILL.md) | Search local coding-agent history (Claude Code, Codex transcripts) with ctx before acting; ctx blame traces a file, line, commit or PR to its session. | Use when prior decisions, attempts or failures may matter, or for a cross-session history report. | - | 69 | 2 |
| [find](plugins/workbench-core/skills/find/SKILL.md) | Find files and facts across work libraries, captured pages and the how-to library: file-name catalog, keyword plus semantic search, related items, newest version. | Use for "find the doc about X", "what do our files say about Y", "latest version of Z". Cites file#pN. | - | 92 | 12 |
| [ingest](plugins/workbench-capture/skills/ingest/SKILL.md) | EXPERIMENTAL. Turns downloaded Teams meeting transcripts and, opt-in, cached Outlook or Graph mail into one knowledge file per meeting or thread, each with a quarantined AI digest. | - | - | 0 | 13 |
| [research](plugins/workbench-core/skills/research/SKILL.md) | Research the web ("research X", low, medium, high or extreme research, deep research, should we adopt Y): tiered searcher agents, a report writer and checks, or a decision list. | Not for a single fact or a code search. | [tests](docs/evidence/web-search-tests.md) | 83 | 2 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Code-graph routing](instructions/rules/code-graph.md) | If a code-graph MCP is installed for the repo (for example tokensave, see THIRD-PARTY.md), prefer its search and callers tools over grep for symbol blast radius: search for the symbol, then ask for callers by node ID, not name. | Loaded in every session | - | 388 | 1 |

### Single files

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [plugins/workbench-kb/scripts/kb_eval.py](plugins/workbench-kb/scripts/kb_eval.py) | known-answer retrieval check for the knowledge base. Does kb_search find the note that holds the answer, near the top, and does it stay quiet about what the KB does not hold? | - | [tests](docs/evidence/retrieval-tests.md) | 0 | 7 |
| [plugins/workbench-kb/scripts/kb_index.py](plugins/workbench-kb/scripts/kb_index.py) | the knowledge base's search index, one SQLite file (stdlib sqlite3, FTS5). | - | [tests](docs/evidence/knowledge-graph-tests.md) | 0 | 3 |
| [plugins/workbench-kb/scripts/kb_search.py](plugins/workbench-kb/scripts/kb_search.py) | full-text search over the knowledge base. Prints `path:line [heading] snippet`, best first. | - | [tests](docs/evidence/retrieval-tests.md) | 0 | 6 |

**Task guides:** [Find a file or an answer](docs/howto/27-find-a-file-or-an-answer.md) · [Add a library to find](docs/howto/28-add-a-library-to-find.md) · [Keep the index fresh](docs/howto/29-keep-the-index-fresh.md) · [Capture intranet pages](docs/howto/30-capture-intranet-pages.md) · [Capture shared files](docs/howto/31-capture-shared-files.md) · [Purge indexed or captured data](docs/howto/32-purge-indexed-or-captured-data.md) · [Unlock meeting transcripts and mail](docs/howto/41-unlock-meeting-transcripts-and-mail.md) · [Which knowledge tool for which question](docs/howto/54-which-knowledge-tool-for-which-question.md) · [Decide whether you need a knowledge graph or vector search](docs/howto/56-do-i-need-a-graph-or-vectors.md) · [Build a grounded, role-aware internal assistant in a visual flow builder](docs/howto/58-build-a-grounded-internal-assistant.md)

**Reference pages:** [Plugging in an enterprise knowledge provider](docs/engineering/knowledge-providers.md) · [How knowledge-base search is built and how to tell it still works](docs/engineering/retrieval-eval.md)

## Memory, saves and compaction

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Compaction](docs/knowledge/compaction.md) | What a context compaction keeps and loses in Claude Code and Codex, what it costs, when it should run (autoCompactWindow), what to write down before it, and how to test your own setting. | Sessions pass 200K tokens, or /autocompact shows a window of 1M. | [tests](docs/evidence/compaction-tests.md) | 0 | 1 |
| [The save system](docs/knowledge/save-system.md) | How a session saves what it learned into Markdown notes (journal, one writer with 3-way merge, the user's words verbatim, caps, credential scan, background push), what it costs, what it loses, and what we dropped. | Work runs for weeks over many sessions. For one project a single notes file is enough. | [tests](docs/evidence/save-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests of compaction](docs/evidence/compaction-tests.md) | A 30-day replay of compaction thresholds, recall before and after real compactions, what Claude Code restores by version, and what a compaction costs. | - | - | 0 | 3 |
| [Tests of session saves](docs/evidence/save-tests.md) | What a session save costs, what it loses, eight writer models compared, and a background writer and a gap list that were built, tested and dropped. | - | - | 0 | 2 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [handoff](plugins/workbench-core/skills/handoff/SKILL.md) | Write a handoff or resume note (usage limit near, work that must survive a restart): a self-contained document a fresh session can execute. | ALWAYS load when a session nears its limit or work must continue elsewhere. | - | 61 | 3 |
| [save](plugins/workbench-kb/skills/save/SKILL.md) | Save this session's knowledge to the Markdown knowledge base (domain notes, active-context.md, a daily log line), then reindex. | Use before /compact, when the user wraps up, when a precompact save is pending, or when work worth keeping happened. | [tests](docs/evidence/save-tests.md) | 67 | 1 |

### Hooks

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [checkpoint](plugins/workbench-core/scripts/checkpoint.py) | PostToolUse(Edit\|Write\|MultiEdit\|NotebookEdit): the post-edit hook. | Runs at PostToolUse | - | 0 | 3 |
| [precompact](plugins/workbench-core/scripts/precompact.py) | PreCompact hook: snapshot the KB's active-context.md, then raise this session's precompact flag, so the next start of this session tells Claude to run the save skill (compaction drops what the session knew). | Runs at PreCompact | - | 0 | 3 |
| [session_start](plugins/workbench-core/scripts/session_start.py) | SessionStart hook: a short banner, the model pins from the USER settings file, generic health warnings, a pending precompact save, dated active-context items that are due, and the knowledge base's active-context.md (re-read on ... | Runs at SessionStart | - | 0 | 5 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Memory protocol (plain-Markdown knowledge base)](instructions/rules/memory-protocol.md) | Auto memory is off in both profiles, so there is one memory system: the knowledge base (KB) at {{KB_ROOT}}, one folder per domain with a HOT.md summary, plus _shared/HOT.md. The save skill owns the exact commands. | Loaded in every session | [tests](docs/evidence/save-tests.md) | 867 | 1 |

### Single files

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [plugins/workbench-kb/scripts/save_driver.py](plugins/workbench-kb/scripts/save_driver.py) | the mechanical half of the save skill. Safe to run from several sessions at once. | - | [tests](docs/evidence/save-tests.md) | 0 | 9 |

**Task guides:** [Save what a session learned](docs/howto/10-save-session-knowledge.md)

## Quality: building, reviewing, testing

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Let a model review code, the way we tested it](docs/knowledge/code-review.md) | A tested code review prompt that makes the reviewer run the changed code - 13 of 15 known defects at $0.58 against 11 of 15 at $1.21 - with rounds, second reviewers, risk levels and limits. | Your own or a colleague's change, on a branch that can run on your machine. Not for code from strangers. | [tests](docs/evidence/code-review-tests.md) | 0 | 1 |
| [Turn repeated errors into fixes that hold](docs/knowledge/errors-and-learning-loop.md) | A learning loop for Claude Code errors - capture each failed call, classify by cause, put the fix in a hook, a rule or a note, log it, and measure what comes back - with counts from nine audits. | The same errors come back and you work with the agent most days. | [tests](docs/evidence/error-audits.md) | 0 | 1 |
| [Build a hook that guards something](docs/knowledge/hooks-and-guards.md) | Design lessons for Claude Code hooks that block or rewrite commands - add rules beside old ones, replay recorded commands, count lost refusals, set time limits, fail open or closed, avoid false blocks, review twice. | A rule without exceptions keeps being broken, and an instruction was not enough. | [tests](docs/evidence/hook-and-guard-tests.md) | 0 | 1 |
| [Hand over a whole job and get a checked result](docs/knowledge/long-jobs.md) | How to let Claude Code finish a whole job alone (autonomous loop, /goal, a lead with workers and a reviewer) when a script and not the agent decides that it is done - design, limits, test runs, cost, and when a plain question is ... | You want to give one goal, leave, and find a finished and checked result. | [tests](docs/evidence/long-job-tests.md) | 0 | 1 |
| [Work with subagents](docs/knowledge/subagents.md) | When to start subagents, how to write a worker prompt with a STOP rule and a return contract, lanes with their own folders, build - attack - verify rounds, memory and rate limits on one PC, and what goes wrong. | A job splits into parts that do not touch the same files, or long reading would fill your session. | [tests](docs/evidence/code-review-tests.md) | 0 | 1 |
| [Test a tool, a prompt or a model so that the result means something](docs/knowledge/testing-method.md) | How to test and how to test the test - published evidence first, positive control, shuffled control, blind judges and their bias, noise floor and ties, held-out and sealed sets, pre-registration - with our own invalid tests as ... | A decision costs money or time every day, or is hard to undo. | [tests](docs/evidence/code-review-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests of code review](docs/evidence/code-review-tests.md) | Six review set-ups on eleven past changes with known defects, scored blind, with cost, p values, and what an independent second review found in one week. | - | - | 0 | 3 |
| [Error audits](docs/evidence/error-audits.md) | Ten audits of red errors in Claude Code sessions from September to December 2026 - counts by class, which fixes held, which came back, and how the counts mislead. | - | - | 0 | 2 |
| [Tests of hooks and guards](docs/evidence/hook-and-guard-tests.md) | How a command guard was tested - replay of recorded calls, rewrapped rows, planted bugs, time limits, false blocks and five review rounds, in counts only. | - | - | 0 | 2 |
| [Tests of long jobs](docs/evidence/long-job-tests.md) | Seven trial jobs for the mission skill with result, time and cost, a replay that asked how many follow-up messages a loop could save, and the holes that green tests hid. | - | - | 0 | 2 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [app-navigator](plugins/workbench-core/skills/app-navigator/SKILL.md) | Add an in-app assistant that answers "where do I do X?" with links into a signed-in web app. | - | - | 0 | 18 |
| [cascade](plugins/workbench-core/skills/cascade/SKILL.md) | Debug, fix, build, refactor, migrate or harden (it is broken, add a feature, root cause, flaky test): diagnose, plan, implement, verify and review by risk, with parallel-slice and best-of-N modes. | - | [tests](docs/evidence/code-review-tests.md) | 69 | 3 |
| [github](plugins/workbench-core/skills/github/SKILL.md) | GitHub through the gh CLI, including Enterprise Server, GHE.com tenants and Managed Users: pull requests, issues, Actions runs and logs, reviews, releases, API queries. | Use for any GitHub task or "which gh command" question. Not for local-only git. | - | 91 | 1 |
| [mcp-builder](plugins/workbench-core/skills/mcp-builder/SKILL.md) | Build an MCP server, or wrap an existing REST or OpenAPI API as curated MCP tools, and test it. | - | - | 0 | 41 |
| [mission](extras/skills/mission/SKILL.md) | Use when a goal or message starts with 'mission:', or the user hands over a whole job to finish without them ('take this and don't stop until it is done', 'I'll be away, get it done'). | - | [tests](docs/evidence/long-job-tests.md) | 88 | 3 |
| [plugin-factory](plugins/workbench-core/skills/plugin-factory/SKILL.md) | Turn a plugin request into a tested plugin: scaffold, hooks, MCP server, tests, CI, validate. | - | - | 0 | 22 |
| [plugin-review](plugins/workbench-core/skills/plugin-review/SKILL.md) | Review someone else's plugin, skill or MCP server (folder, .zip, .skill, .plugin) and give one verdict. | - | - | 0 | 7 |
| [ratchet](plugins/workbench-core/skills/ratchet/SKILL.md) | Fix and re-audit a target in rounds until two consecutive rounds find nothing new, each fix locked behind a test proven to fail without it. | Use for "audit this in rounds", "until there are no new findings", or when work was declared done too early. | - | 69 | 1 |
| [repo-fix](plugins/workbench-core/skills/repo-fix/SKILL.md) | Review and fix a GitHub repository end to end: clone to a scratch folder, baseline the tests, fix on a branch with a failing test first; a draft PR only when asked. | Use for "fix this repo", "review this repository", "clean up this codebase", "fix the bugs in this project". | - | 98 | 3 |
| [repo-review](plugins/workbench-core/skills/repo-review/SKILL.md) | Review a repository, pull request or local folder you did not write, read-only and isolated: scratch folder, findings to local files. | Use for "review this PR", "look over this repo", "check this plugin folder". | - | 80 | 5 |
| [skill-scan](plugins/workbench-core/skills/skill-scan/SKILL.md) | Security-scan installed Claude Code skills (or any folder) with NVIDIA SkillSpector and report per-skill risk. | Use when a skill or plugin was just installed or written, or before trusting third-party skill code. | - | 79 | 3 |
| [spawn](plugins/workbench-core/skills/spawn/SKILL.md) | Delegate to a subagent (before any Agent call): pick the agent, then write a prompt it can run without your context, especially for work that depends on project knowledge, hosts or money. | - | [tests](docs/evidence/code-review-tests.md) | 53 | 1 |

### Agents

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [blue-verify](plugins/workbench-core/agents/blue-verify.md) | BLUE gate of a build/attack/verify run: verify a build, review a change before merge, break a red/blue/green tie, or judge a high-stakes one-shot where a wrong answer is expensive. Read-only verdict | NOT for routine dev (do it inline) and NOT for diagnosing a live failure. | [tests](docs/evidence/code-review-tests.md) | 91 | 2 |
| [breadth](plugins/workbench-core/agents/breadth.md) | Collector for work that is not web search: reads local files, repos, logs and KB notes, drives a named site or browser flow and runs read-only CLI or MCP loops, and returns findings with locators for the caller to judge. | - | [tests](docs/evidence/code-review-tests.md) | 86 | 2 |
| [flagship](plugins/workbench-core/agents/flagship.md) | Hard, ambiguous or long-horizon BUILD work that needs the top tier: a design or migration with no obvious shape, a multi-hour build, an irreversible change, or a problem a worker already failed | NOT for review gates (blue-verify), adversarial passes (red-team), or work a worker can do: collecting, running ops on a machine, implementing an already-planned slice, ... | [tests](docs/evidence/code-review-tests.md) | 144 | 4 |
| [green-team](plugins/workbench-core/agents/green-team.md) | GREEN lane of a red/blue/green or best-of-N run: an independent alternative solution or clean-slate rebuild plan, on a different model from BLUE (Opus). It never sees the BLUE work. | NOT for attacking (red-team) or judging (blue-verify). | [tests](docs/evidence/code-review-tests.md) | 67 | 2 |
| [implementer](plugins/workbench-core/agents/implementer.md) | Build worker for one planned slice of a multi-slice run (2 or more disjoint slices): implement exactly the owned files, run the slice's acceptance test, report the diff and the test output. | NOT for diagnosis or planning (flagship), terminal or infrastructure slices (ops-runner), or review (blue-verify). | [tests](docs/evidence/code-review-tests.md) | 84 | 4 |
| [ops-runner](plugins/workbench-core/agents/ops-runner.md) | Server and application operations: health triage, Docker and Compose, host and OS admin, DNS, reverse proxies, TLS and firewalls, deploy pipelines and CI runners. | Use for anything that runs on or changes a server. Reads the infrastructure domain of the knowledge base for hosts before acting; this file names no host. | [tests](docs/evidence/code-review-tests.md) | 98 | 2 |
| [red-team](plugins/workbench-core/agents/red-team.md) | Adversarial pass: attack a plan, design, draft, diff or finding and try to break it. | Use for pre-mortems, refuting a blue-verify result, and the RED lane of any red/blue run. The FINAL verify of a run belongs to blue-verify. | [tests](docs/evidence/code-review-tests.md) | 82 | 2 |
| [researcher](plugins/workbench-core/agents/researcher.md) | Research report writer: turns searcher and breadth findings into one ranked, sourced answer (vendor or technology evaluation, comparison, literature review) and re-opens the sources its conclusions rest on. | NOT for the search lanes (searcher), a single fact (inline), code search (breadth with the code graph) or a legal, tax or medical report (flagship, then blue-verify). | [tests](docs/evidence/code-review-tests.md) | 101 | 2 |
| [scout](plugins/workbench-core/agents/scout.md) | Small-model reader for text or files HANDED to it: extract, classify, reformat, deduplicate, summarise or digest logs, transcripts, documents or search results into facts with locators, in a few tool calls. Makes no file edits. | NOT for web research or tool loops (searcher, breadth), facts from memory, code, ops, security, regulated work (legal, tax, medical, compliance), final deliverables or ... | [tests](docs/evidence/code-review-tests.md) | 114 | 2 |
| [searcher](plugins/workbench-core/agents/searcher.md) | Web searcher for ONE sub-question: searches the web, reads the pages and returns sourced facts. | Use for every web-lookup lane: the search lanes of low, medium and high research, find-every-X sweeps, product and vendor lookups, anything that needs several web ... | [tests](docs/evidence/code-review-tests.md) | 98 | 2 |
| [security-auditor](plugins/workbench-core/agents/security-auditor.md) | Security review, read-only: CVE and dependency risk, secret and credential exposure sweeps, infrastructure hardening, supply-chain review, OWASP issues, and the repo's own security scanners before a PR. | Use proactively before shipping anything that touches auth, secrets or a public surface. | [tests](docs/evidence/code-review-tests.md) | 82 | 2 |
| [sonnet-max](plugins/workbench-core/agents/sonnet-max.md) | Sonnet at MAX effort. | Use ONLY when the user explicitly asks for Sonnet at max effort; all other routing follows rules/model-policy.md. | [tests](docs/evidence/code-review-tests.md) | 41 | 1 |

### Hooks

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [bug_hint](plugins/workbench-core/scripts/bug_hint.py) | Hook script that names the matching bug card in one short line. Detectors: <KB root>/_shared/bug-detectors.json, else the workbench kit copy, else this kit's kb-template (first readable file wins). | Runs at PostToolUseFailure | - | 0 | 3 |
| [finish_check](plugins/workbench-core/scripts/finish_check.py) | Stop hook, OPT-IN (not in hooks.json; README.md shows how to switch it on): when the last reply hands the user a list of work Claude could still do itself, block the stop once and tell it to do that work. | Off until you add it to your settings yourself | - | 0 | 4 |

### Tools

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [error-mine](tools/error-mine/README.md) | Finds the tool calls that fail most often across your Claude Code sessions, grouped by root cause, so you can fix the rule, hook, script or habit behind them instead of paying for the same failure every week. | - | [tests](docs/evidence/error-audits.md) | 0 | 4 |
| [rules-quiz](tools/rules-quiz/README.md) | Do your rules actually hold? Four everyday scenarios each tempt the assistant to break one rule from docs/rules-card.md. | - | - | 0 | 3 |
| [skill-probe](tools/skill-probe/README.md) | Does a skill start when it should and stay quiet when it should not? Write the prompts that should start it and the near misses that should not as patterns | - | - | 0 | 4 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Git mechanics (Standing Order 1 in CLAUDE.md)](instructions/rules/git.md) | Branch off the default branch first. Never switch the branch of a checkout another session is using: create a worktree instead (git worktree add ../<repo>-<topic> -b <branch>). | Loaded in every session | - | 270 | 1 |
| [Judgment procedures (read on demand; not imported)](instructions/rules/judgment.md) | The rules say what to do. This file says how to decide when no rule fires or a call feels ambiguous. Read the section whose trigger matches. | Read on demand | - | 0 | 1 |
| [Test-validity checklist (test the test before trusting a pass or a null)](instructions/rules/test-validity.md) | Read this before any adopt or reject decision, any gate, and any benchmark claim. A null result that fails an item is UNTESTED, not a rejection. A pass that fails an item is not evidence. This file is read on demand | Read on demand | [tests](docs/evidence/code-review-tests.md) | 0 | 1 |
| [Verification and measurement](instructions/rules/verification.md) | A green check is not evidence: verify the artifact. HTTP 200 is not "done". A passing CI run says the checks passed, not that the change works. | Loaded in every session | - | 853 | 1 |
| [How we work](instructions/working-style.md) | Personal preferences go in USER.md; USER.md wins over this file. | Loaded in every session | - | 265 | 1 |

### Templates

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [GitHub Actions templates for claude-code-action](templates/github-actions/README.md) | Two workflow files to copy into a repository you control. They are documentation: the kit never installs or runs them. Read this page, then adapt, then merge them through your normal review. | - | - | 0 | 3 |

### Single files

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [kb-template/_shared/bug-cards.md](kb-template/_shared/bug-cards.md) | Bug cards: recurring failures and how to fix them | - | [tests](docs/evidence/error-audits.md) | 0 | 1 |
| [kb-template/_shared/bug-detectors.json](kb-template/_shared/bug-detectors.json) | Data file that goes with the article. | - | [tests](docs/evidence/error-audits.md) | 0 | 1 |
| [plugins/workbench-core/hooks](plugins/workbench-core/hooks/hooks.json) | Folder that goes with the article. | - | [tests](docs/evidence/hook-and-guard-tests.md) | 0 | 1 |

**Task guides:** [Write your own skill or hook, with a test](docs/howto/14-write-a-skill-or-hook.md) · [Connect a read-only GitHub MCP server](docs/howto/15-connect-the-github-mcp-server.md) · [Use GitHub Enterprise hosts with gh](docs/howto/16-github-enterprise-hosts.md) · [Review code you did not write, safely](docs/howto/17-review-an-unfamiliar-repo-safely.md) · [Fix a bug with the bug playbook](docs/howto/18-fix-a-bug-with-the-playbook.md) · [Add Claude to a repository's CI](docs/howto/19-ci-with-claude-code-action.md) · [Scaffold a plugin](docs/howto/21-scaffold-a-plugin.md) · [Build an MCP server](docs/howto/22-build-an-mcp-server.md) · [Wrap an API as an MCP server](docs/howto/23-wrap-an-api-as-mcp.md) · [Review a plugin or skill](docs/howto/24-review-a-plugin-or-skill.md) · [Enable an enterprise MCP server](docs/howto/26-enable-an-enterprise-mcp-server.md) · [Add an in-app navigation assistant](docs/howto/42-add-an-in-app-navigation-assistant.md) · [Fix a red error message in Claude Code](docs/howto/43-fix-a-red-error-in-claude-code.md) · [Build an eval for a feature that calls Claude](docs/howto/48-build-an-eval.md) · [Check that skills fire and rules hold](docs/howto/51-check-that-skills-fire-and-rules-hold.md)

**Reference pages:** [Authoring: skills, agents, hooks, permission rules and rule files](docs/AUTHORING.md) · [Bridging existing APIs to Claude](docs/engineering/api-bridges.md) · [Building MCP servers that work with Claude](docs/engineering/mcp-servers.md) · [Reviewing plugins and skills](docs/engineering/plugin-review.md) · [Plugins playbook](docs/plugins-playbook.md) · [Rules card](docs/rules-card.md)

## Speed

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Make a slow thing fast, with proof](docs/knowledge/speed.md) | How to speed up hooks, scripts, tests, searches and agent work - split the wall clock, fix the biggest share, prove equal results - with every speedup we measured, what we rejected, and when a Rust port pays. | A person waits for it several times a day. Not for waits on a model or a server. | [tests](docs/evidence/speed-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Rust port tests: two porting tools head to head, and where a port pays](docs/evidence/rust-port-tests.md) | Two porting tools (rust-anything and fast-anything) head to head on four programs, three full ports by agents, how good their own checks are, and where a Rust port pays or does not. | - | - | 0 | 2 |
| [Speed tests](docs/evidence/speed-tests.md) | Before and after, sample, proof of equal results and doubts for each speedup of hooks, tests, searches, saves and Rust ports, and for the ideas that failed. | - | - | 0 | 2 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [rust-port](extras/skills/rust-port/SKILL.md) | Make Python or JS/TS code faster with Rust, verified: decide if Rust is the lever, measure, pick the unit and engine (rust-anything or fast-anything), sample cases, pass four gates, ship with an undo. | Use for 'port to Rust', 'make X fast', 'rebuild Postgres in Rust'. NOT for model or network waits. | [tests](docs/evidence/speed-tests.md) | 97 | 11 |
| [speed-audit](extras/skills/speed-audit/SKILL.md) | Use for 'make X faster', 'why is X slow', 'speed up', 'optimize', 'latency', 'it takes forever', and before shipping anything a person waits on or a build that adds work to a hot path. | - | [tests](docs/evidence/speed-tests.md) | 77 | 1 |

## The machine: Windows, shell, setup, policy

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Browser automation](docs/knowledge/browser-automation.md) | Which browser tool to use when (fetch, playwright-cli, Playwright MCP, Claude in Chrome, Edge on a company PC), why headless, element references, find instead of snapshot, waits on conditions, sessions, tests, tokens, safety. | You test a web app you build, read pages that need JavaScript, or repeat steps in internal web tools you may automate. | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 1 |
| [Fast screen control on Windows](docs/knowledge/fast-screen-control.md) | How fast computer use is built on Windows (one look, many actions per call, native SendInput, UI Automation names, measured times), the safety gates it needs and the ones we got wrong, why the kit ships a look-only tool, and ... | The agent must see a Windows program that has no API. Not for web pages. | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 1 |
| [Keep an agent setup current and healthy](docs/knowledge/infrastructure-upkeep.md) | Upkeep of a Claude Code or Codex setup - desired versions, inventory, one status command, nightly regression suite, red list, verdict ledger, weekly tool radar and an upgrade gate - and a small version for one laptop. | You change your agent setup often, or it runs on several machines. | [tests](docs/evidence/speed-tests.md) | 0 | 1 |
| [Audit a Windows laptop, disk and hardware, without changing it](docs/knowledge/laptop-audit.md) | Read-only audit of a Windows laptop - what fills the disk, which caches are safe to clear, proof of a backup copy by checksum, RAM type, slots and channels, SSD, free M.2 slot, battery - with one script and the values Windows ... | A Windows disk is full, or you want to know which RAM or SSD fits. | [tests](docs/evidence/laptop-audit-tests.md) | 0 | 1 |
| [WSL and Windows](docs/knowledge/wsl-and-windows.md) | Native Windows or WSL2 for Claude Code and Codex, with numbers; .wslconfig and wsl.conf; company proxy, TLS inspection and VPN; what needs IT | You decide between native Windows and WSL2, or one of them is slow. | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Browser, screen and Windows tests](docs/evidence/browser-and-screen-tests.md) | Our tests of playwright-cli snapshot, find, screenshot and click cost, page waits, agent-browser upgrades, the hidden desktop, fast screen clicks, remote desktops, process start and first file reads on Windows. | - | - | 0 | 5 |
| [Tests of the laptop audit script](docs/evidence/laptop-audit-tests.md) | What was checked on the read-only laptop audit script - no writing command, sizes against a second method, language modes - and which hardware values Windows got wrong on one laptop. | - | - | 0 | 1 |
| [Page reader and multi-edit tests](docs/evidence/page-reader-tests.md) | Tests behind the Rust page reader and the exact multi-edit tool. | - | - | 0 | 3 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [cleanup](plugins/workbench-core/skills/cleanup/SKILL.md) | Archive confirmed dead code into _archive/ with a restore manifest. Never hard-deletes; confirm-gated. | - | - | 0 | 4 |
| [laptop-audit](plugins/workbench-core/skills/laptop-audit/SKILL.md) | Audit a Windows laptop's disk and hardware (disk full, what takes the space, SSD health, RAM and upgrade options, battery): read-only script, then a ranked list. Changes nothing. | - | - | 0 | 2 |
| [mcp-heal](plugins/workbench-core/skills/mcp-heal/SKILL.md) | Probe every MCP server and report OK / DEGRADED / DOWN with the fix for each. | - | - | 0 | 2 |
| [pc-checkup](extras/skills/pc-checkup/SKILL.md) | Read-only health check of this Windows PC with a ranked problem list. | Run only when asked. | - | 0 | 3 |
| [setup](plugins/workbench-core/skills/setup/SKILL.md) | Set up, onboard or keep this machine's workbench healthy: install, USER.md interview, doctor, backup, profiles. | - | - | 0 | 4 |
| [setup-audit](plugins/workbench-core/skills/setup-audit/SKILL.md) | Audit this machine's Claude Code setup (is it current, audit the setup, instructions ignored, upgrade a plugin or skill): versions, hooks, instruction files, skills, MCP, knowledge base, tokens. Reports first | ALWAYS load when instructions, hooks or the KB seem stale, ignored or contradictory. | [tests](docs/evidence/speed-tests.md) | 87 | 3 |
| [vdi-drive](plugins/workbench-core/skills/vdi-drive/SKILL.md) | Drive a remote desktop shown as an image in a browser (Citrix, Horizon, Azure Virtual Desktop, noVNC). | OPT-IN: needs written authorisation. | - | 0 | 12 |

### Hooks

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [config_change_log](plugins/workbench-core/scripts/config_change_log.py) | ConfigChange hook: one timestamped line per settings change (which source, which file), so a silent mid-session change, such as a model pin flipping, can be traced afterwards. Useful evidence for a security review. | Runs at ConfigChange | - | 0 | 3 |
| [cred_check](plugins/workbench-core/scripts/cred_check.py) | Stop hook: if Claude's last message contains a credential-shaped value, block the stop once and ask it to say so plainly (the value is now in the transcript and should be rotated) without repeating the value. | Runs at Stop | - | 0 | 3 |
| [instructions_loaded](plugins/workbench-core/scripts/instructions_loaded.py) | InstructionsLoaded hook (observability only: the event takes no decision). OFF unless WORKBENCH_LOG_INSTRUCTIONS=1, because it fires for every instruction file of every session. | Runs at InstructionsLoaded | - | 0 | 3 |
| [usage_brake](plugins/workbench-core/scripts/usage_brake.py) | PreToolUse hook on every tool, OPT-IN (not in hooks.json; README.md shows how to switch it on): the usage brake. It stops a session before a usage limit cuts it off mid-change, so the work gets saved. | Off until you add it to your settings yourself | - | 0 | 3 |

### Tools

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [hidden-desktop](tools/hidden-desktop/README.md) | Warning: ask IT before you use this on a company PC. Malware uses hidden desktops too, so endpoint protection may flag or stop it, and a block can look like a security incident with your name on it. | - | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 4 |
| [mcp-healer](tools/mcp-healer/README.md) | Keeps your user-scope MCP servers matching a golden file you own, and probes each one for real. Run it through the mcp-heal skill, or directly: | - | - | 0 | 3 |
| [mcp-nowin](tools/mcp-nowin/README.md) | On Windows, a stdio tool server that is a console program, or that is started through a cmd /c wrapper, opens a console window every time Claude Code starts it. | - | - | 0 | 3 |
| [memcap](tools/memcap/README.md) | Run a heavy command (a big test suite, a fuzz run, an eval, a model job) with a memory ceiling, which keeps a runaway job from exhausting memory. | - | - | 0 | 3 |
| [reap-browsers](tools/reap-browsers/README.md) | Finds headless Chrome and Edge processes whose script died without closing them. It reports; with --apply it closes them. | - | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 4 |
| [redact-settings](tools/redact-settings/README.md) | Copy a Claude Code settings.json (or an MCP config) with every value that could be a secret masked, before you share it with IT, a colleague or a bug report. The source is never changed. | - | - | 0 | 3 |
| [screen-control](tools/screen-control/README.md) | Warning: ask IT before you use this on a company PC. It sends pictures and text of your screen to the model, and endpoint protection may flag screen capture. It is off by default: nothing in the kit registers it. | - | [tests](docs/evidence/browser-and-screen-tests.md) | 0 | 7 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Browser automation](instructions/rules/browser.md) | Cheapest first: an API or a plain page read, then a browser tool that names elements, pixels last. | Loaded in every session | [tests](docs/evidence/browser-and-screen-tests.md) | 346 | 1 |
| [Corporate environment (managed Windows laptop)](instructions/rules/corporate-environment.md) | Assumed: a managed Windows 11 laptop (Entra ID, Intune) with WSL2; Microsoft 365 with SharePoint and OneDrive; a TLS-inspecting proxy; GitHub Enterprise; a Claude Team or Enterprise seat that may carry managed settings. | Loaded in every session | - | 396 | 1 |
| [Corporate setup reference (read on demand; not imported)](instructions/rules/corporate-setup.md) | The rules live in corporate-environment.md. This file holds the how-to steps. | Read on demand | - | 0 | 1 |
| [Environment and shell (managed Windows: Git Bash, PowerShell, WSL)](instructions/rules/env-and-shell.md) | Shell mechanics; the environment itself is rules/corporate-environment.md. | Loaded in every session | [tests](docs/evidence/browser-and-screen-tests.md) | 927 | 1 |
| [Tool routing (use these without being asked)](instructions/rules/tool-routing.md) | MCP tool schemas are deferred at startup: search with ToolSearch before you ever claim a configured tool is unavailable. | Loaded in every session | - | 893 | 1 |

### Fixes

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Windows 11 kernel token leak: what it is, how it was found, how to fix it](extras/fixes/windows-token-leak/README.md) | Microsoft fixed it in KB5132057, the optional preview update of 2026-11-19 (OS builds 26200.10075 for 25H2 and 26300.10075 for 26H2). | - | - | 0 | 3 |

### Single files

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [docs/knowledge/assets/laptop_audit.ps1](docs/knowledge/assets/laptop_audit.ps1) | Script that goes with the article. | - | [tests](docs/evidence/laptop-audit-tests.md) | 0 | 1 |
| [docs/knowledge/assets/stack.example.json](docs/knowledge/assets/stack.example.json) | Data file that goes with the article. | - | [tests](docs/evidence/speed-tests.md) | 0 | 1 |
| [docs/knowledge/assets/stack_status.py](docs/knowledge/assets/stack_status.py) | stack_status.py - one read-only answer to "is my setup in order?". Standard library only. | - | [tests](docs/evidence/speed-tests.md) | 0 | 1 |

**Task guides:** [Set up Claude Code and the kit on your first day](docs/howto/01-setup-first-day.md) · [Read the capability report](docs/howto/02-read-the-capability-report.md) · [Ask IT for access, the right way](docs/howto/03-ask-it-for-access.md) · [Work behind a proxy that re-signs HTTPS](docs/howto/04-proxies-and-tls-inspection.md) · [Set up WSL2 and resume after the reboot](docs/howto/05-wsl-setup-and-resume.md) · [Upgrade the kit, or remove it completely](docs/howto/06-upgrade-and-uninstall.md) · [Keep each client or project in its own profile](docs/howto/07-client-profiles.md) · [Understand permission modes and cut the prompts you can](docs/howto/08-permission-modes-and-prompts.md) · [Run Claude without you at the keyboard, and schedule it](docs/howto/12-headless-and-scheduled-runs.md) · [Run the doctor and keep a tested backup](docs/howto/13-run-the-doctor-and-backups.md) · [When a policy blocks you](docs/howto/39-when-a-policy-blocks-you.md) · [Update the tools setup installed](docs/howto/44-update-the-tools.md) · [Drive a browser from the command line, headless](docs/howto/45-browser-headless.md) · [Audit your setup and clean up dead code](docs/howto/53-audit-and-clean-up.md) · [Run Claude Code on a virtual desktop](docs/howto/55-claude-code-on-a-virtual-desktop.md)

**Reference pages:** [Setup runbook (for the Claude Code session doing the setup)](docs/SETUP-RUNBOOK.md) · [Admin asks: what to ask IT](docs/admin-asks.md) · [Headless runs and scheduling](docs/headless-and-scheduling.md) · [Known limits](docs/known-limits.md) · [MCP servers](mcp/README.md) · [Runbooks](docs/runbooks.md) · [Settings: two profiles and optional plugin sets](settings/SETTINGS.md) · [Troubleshooting](docs/troubleshooting.md)

## Output: documents, decks, PDF, UI

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Web interfaces](docs/knowledge/frontend-design.md) | How we build and review a web UI (frontend, dashboard, page, design system, brand spec, dark mode) with a token plan, twenty rules and a screenshot loop that checks accessibility, overflow and focus at four widths. | You build or review a page, a dashboard or an app screen. | [tests](docs/evidence/frontend-tests.md) | 0 | 1 |
| [PDF reports](docs/knowledge/pdf-reports.md) | How we make and check a PDF report from HTML and print CSS with Edge headless (print-to-pdf, bookmarks, page numbers, tagged), with Typst as the way out, and which silent failures the checker catches. | You turn a result into a PDF that people read, print or file. | [tests](docs/evidence/deck-and-pdf-tests.md) | 0 | 1 |
| [PowerPoint decks](docs/knowledge/powerpoint-decks.md) | How we build and check a PowerPoint deck (pptx, slides, presentation) from a company template with python-pptx, native charts, a defect checker and a look at every rendered slide. | You make a deck on a company template and people will edit it afterwards. | [tests](docs/evidence/deck-and-pdf-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests behind the deck and PDF skills](docs/evidence/deck-and-pdf-tests.md) | What we measured for PowerPoint decks and PDF reports: text-fit estimate against PowerPoint, 43 Office designs, seeded PDF faults, and blind comparisons of old skill, new skill, free design with rules, and no skill. | - | - | 0 | 3 |
| [Tests behind the web interface skill](docs/evidence/frontend-tests.md) | What we measured for the ui-build skill: seeded faults the screenshot checker finds, and one dashboard page built with the old skill, the new skill and no skill. | - | - | 0 | 2 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [brand-spec](plugins/workbench-core/skills/brand-spec/SKILL.md) | Old name: now part of ui-build. Starts its brand interview, which writes BRAND_SPEC.md. | - | - | 0 | 2 |
| [branded-deck](plugins/workbench-biz/skills/branded-deck/SKILL.md) | Apply a brand (colours, fonts, layouts, tone) to a slide outline and produce a build spec, or the deck itself where file creation is available. | Use when asked to make slides on-brand or turn an outline into a deck. | [tests](docs/evidence/deck-and-pdf-tests.md) | 61 | 1 |
| [diagram](plugins/workbench-core/skills/diagram/SKILL.md) | Turn an English description or Mermaid text into a diagram: .mmd source, editable .excalidraw, SVG and PNG, rendered offline in a local browser. | Use for flowcharts, sequence, state and architecture sketches for docs, decks and pull requests. | - | 86 | 5 |
| [office-docx](plugins/workbench-core/skills/office-docx/SKILL.md) | Build a Word document (.docx) from an outline, Markdown or a corporate template. | Use for "write a memo", "make this a Word doc", "use our template", "turn notes into a report". | - | 71 | 7 |
| [office-pptx](plugins/workbench-core/skills/office-pptx/SKILL.md) | Build or change a PowerPoint deck (.pptx) on the company template with native charts and tables, check it for overflow, overlap and leftovers, render and look. | Use for "make a deck", "turn this into slides", "use our template", "check this deck". | [tests](docs/evidence/deck-and-pdf-tests.md) | 88 | 8 |
| [office-render](plugins/workbench-core/skills/office-render/SKILL.md) | Render a .pptx, .docx, .xlsx or .pdf to one PNG per page for visual QA ("does the deck look right", "render this document"), and make a scrubbed copy of a file. | - | [tests](docs/evidence/deck-and-pdf-tests.md) | 48 | 8 |
| [office-xlsx](plugins/workbench-core/skills/office-xlsx/SKILL.md) | Build or edit Excel workbooks (.xlsx) with openpyxl like a careful analyst: live formulas, input colour convention, named styles; recalculate and check for formula errors. | Use for "make a spreadsheet", "build a model", "add a summary sheet", "fix this workbook". | - | 92 | 7 |
| [pdf-report](plugins/workbench-core/skills/pdf-report/SKILL.md) | Build a polished PDF report, memo or handout from HTML or Markdown with Edge, check it, then merge, split, stamp or fill PDFs. | Use for "make a PDF report", "merge PDFs". | [tests](docs/evidence/deck-and-pdf-tests.md) | 61 | 17 |
| [ui-build](plugins/workbench-core/skills/ui-build/SKILL.md) | Build, change or review a web UI: design system or brand spec first, token plan, every state, then screenshots at four widths in light and dark with accessibility and overflow checks. | Use for "build this page", "review this UI", "dark mode", "brand spec". | [tests](docs/evidence/frontend-tests.md) | 89 | 7 |

**Task guides:** [Scrub a document before sending it](docs/howto/36-scrub-a-document-before-sending.md) · [Labelled and confidential files](docs/howto/37-labelled-and-confidential-files.md) · [Draw a diagram for a document, deck or pull request](docs/howto/46-draw-a-diagram-offline.md) · [Lock a brand spec, then build and review a UI against it](docs/howto/47-lock-a-brand-spec-and-review-a-ui.md) · [Check a document for hidden text](docs/howto/52-check-a-document-for-hidden-text.md) · [Make a report PDF](docs/howto/57-make-a-report-pdf.md)

## Product work: tickets, Claude on the web, business skills

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [What works where on Claude web, desktop, Cowork, Claude Code and ChatGPT](docs/knowledge/claude-web-plugins-and-connectors.md) | What a skill, plugin, connector, MCP App and artifact can and cannot do on each surface, which admin switches they need, how to roll one plugin out to a company, and how to test it. | People should use your skills on claude.ai or the desktop app, or you roll a plugin out in a company. | [tests](docs/evidence/ticket-writing-tests.md) | 0 | 1 |
| [Turning notes, calls, pages and designs into good Jira tickets](docs/knowledge/jira-confluence-ticket-canvas.md) | How to build a ticket assistant for product managers with skills, Atlassian's MCP server, a small MCP server of your own and a canvas (MCP App), with ADF, field mapping, limits, confirmation, prompt injection, duplicates, audit ... | You write tickets from notes, calls or specs, or build a tool that does. | [tests](docs/evidence/ticket-writing-tests.md) | 0 | 1 |

### Test results

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Tests behind the ticket skills and the ticket-canvas template](docs/evidence/ticket-writing-tests.md) | Ticket skills against no skill on invented inputs with two blind judges, in two rounds, plus the checks of the ticket-canvas server. | - | - | 0 | 3 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [clean-up-backlog](plugins/workbench-biz/skills/clean-up-backlog/SKILL.md) | Review a Jira backlog or export and propose what to close, merge, split or clarify, with evidence. | Use for backlog clean-up, grooming or stale tickets. Changes nothing. | [tests](docs/evidence/ticket-writing-tests.md) | 51 | 1 |
| [excel-analyst](plugins/workbench-biz/skills/excel-analyst/SKILL.md) | Analyse tabular data from Excel, CSV or pasted rows. Profiles and cleans it, answers questions, states assumptions and checks totals. | Use whenever data needs analysing. | - | 50 | 1 |
| [find-duplicate-tickets](plugins/workbench-biz/skills/find-duplicate-tickets/SKILL.md) | Find duplicate or related Jira tickets for a draft, a bug or a list, with quoted evidence and link suggestions. | Use before creating a ticket or for "do we already have this". Never closes. | [tests](docs/evidence/ticket-writing-tests.md) | 57 | 1 |
| [improve-jira-ticket](plugins/workbench-biz/skills/improve-jira-ticket/SKILL.md) | Improve, split or readiness-check an existing Jira ticket or story. INVEST check, short rewrite with testable criteria, before and after, questions for missing facts. | - | [tests](docs/evidence/ticket-writing-tests.md) | 51 | 1 |
| [meeting-to-actions](plugins/workbench-biz/skills/meeting-to-actions/SKILL.md) | Write up a meeting from a transcript or notes, with decisions, actions (owner, due date), risks, open questions and a follow-up email draft. | Use for syncs, calls, standups, or to minute a meeting. | - | 58 | 1 |
| [status-report](plugins/workbench-biz/skills/status-report/SKILL.md) | Write a weekly or monthly status report from raw notes, with overall RAG, KPIs, milestones, risks, asks and next steps. | Use for a status report, weekly update or steering summary. | - | 53 | 1 |
| [test-cases-from-requirements](plugins/workbench-biz/skills/test-cases-from-requirements/SKILL.md) | Create test cases from requirements or user stories, with positive, negative, boundary and data cases, Gherkin and a coverage map. | Use for test cases, a test plan or QA scenarios. | - | 57 | 1 |
| [web-packager](plugins/workbench-core/skills/web-packager/SKILL.md) | Check whether a skill or plugin can be uploaded to claude.ai and build the upload zip. Never uploads. | - | - | 0 | 4 |
| [write-jira-tickets](plugins/workbench-biz/skills/write-jira-tickets/SKILL.md) | Turn notes, a meeting, a spec, a wiki page or a design into Jira epics and stories with testable criteria, a source per ticket and open questions. | Use for tickets, user stories, a backlog or a requirements breakdown. | [tests](docs/evidence/ticket-writing-tests.md) | 63 | 1 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Work workflows (read on demand; not imported)](instructions/rules/work-workflows.md) | Read the section that matches the task before you start. Each lists the skills, the steps, and what "done" means. The rules in CLAUDE.md and rules/*.md still bind; this file only orders the work. | Read on demand | - | 0 | 1 |

### Templates

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [ticket-canvas: check, preview, confirm, write](templates/ticket-canvas/README.md) | A small MCP server that puts a gate between "Claude wrote some tickets" and "they are in Jira". It ships with a fake Jira in memory, so everything runs without an account, a network call or a credential. | - | [tests](docs/evidence/ticket-writing-tests.md) | 0 | 7 |

**Task guides:** [Package a skill for the web](docs/howto/25-package-a-skill-for-the-web.md) · [Turn notes, a meeting, a spec or a design into Jira tickets](docs/howto/33-requirements-to-stories.md) · [Turn meeting notes into actions](docs/howto/34-meeting-notes-to-actions.md) · [Write a status report](docs/howto/35-status-report.md)

**Reference pages:** [Business skill catalog](docs/business-catalog.md)

## This repository, and Claude with GPT

### Articles

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [Claude and GPT from one source](docs/knowledge/claude-and-gpt.md) | How to use one set of skills, instructions, agents, hooks and MCP servers in Claude Code, Codex, Claude on the web and ChatGPT, what each of them loads and from where, what does not carry over, and how this repository is packaged ... | You use both agents, or colleagues use the other one. | - | 0 | 1 |
| [Build and keep a good repository, for people and agents](docs/knowledge/github-repos.md) | Checklists for a one-person repository, a kit that others copy from, and private repositories - README, AGENTS.md and CLAUDE.md, manifests, tests, protection, secrets - with the measured evidence and what is noise. | You start or tidy a repository that other people or agents will use. | - | 0 | 1 |
| [Make the kit your own](docs/knowledge/make-it-your-own.md) | How a machine with its own setup audits this repository and builds its own version - one command that compares everything, four ways to use a piece (read, adapt, take, skip), and per piece what you may change freely and what has ... | Your setup is different on purpose and you want the ideas without the exact files. | - | 0 | 1 |

### Skills

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [build-github-repo](plugins/workbench-core/skills/build-github-repo/SKILL.md) | Create, repair or audit a GitHub repository (new repo, set up this project, repo hygiene, stale branches): README, AGENTS.md, CLAUDE.md, ignore and attribute files, licence, one check command, CI and settings. | - | - | 68 | 1 |
| [kit-update](plugins/workbench-core/skills/kit-update/SKILL.md) | Update the workbench kit, then verify it. | Use for "check the new stuff and go", "update the kit", a carried release zip, a pending post-update verify, or approvals off. Not for updating Claude Code. | - | 57 | 2 |

### Tools

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [fetch-upstream](tools/fetch-upstream/README.md) | Opt-in download of third-party skills this kit recommends but does not ship, each pinned to an exact commit or published package version and verified file by file against SHA-256. | - | - | 0 | 8 |
| [git-credscan](tools/git-credscan/README.md) | A pre-commit check that blocks a commit when the lines it ADDS carry a credential-shaped value (cloud keys, tokens, private-key headers, connection strings with passwords, NAME=secret assignments). | - | - | 0 | 3 |

### Rules

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [claude-workbench: core instructions](instructions/CLAUDE.md) | The core instruction file: who does what, standing orders, and the list of rule files it loads. | Loaded in every session | - | 867 | 1 |

### Templates

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [About me (work identity)](templates/USER.md) | A one-page form: who you are at work, your systems and your preferences. | - | - | 0 | 1 |

### Single files

| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |
|---|---|---|---|---|---|
| [extras/codex/agents](extras/codex/agents/blue-verify.toml) | Folder that goes with the article. | - | - | 0 | 12 |
| [tools/build_codex.py](tools/build_codex.py) | write the files Codex and ChatGPT need from the Claude Code originals, so there is one source. | - | - | 0 | 5 |
| [tools/scrub_scan.py](tools/scrub_scan.py) | find personal or sensitive identifiers before the kit is published. | - | - | 0 | 1 |
| [tools/take.py](tools/take.py) | download ONE piece of this repository into a folder you name, by commit, and check every file. | - | - | 0 | 1 |

**Reference pages:** [How we work](docs/HOW-WE-WORK.md)
