# claude-workbench

A tested working setup for Claude Code, with the reasons and the numbers behind it: which model for which work, what saves
tokens, how notes and search work, how to build and review code, decks, PDFs and tickets. Most of it also works in Codex,
Claude on the web and ChatGPT.

It is for people who use an AI agent every day at work, also on a managed company laptop without admin rights. **It is a catalog,
not a package you have to swallow:** read a topic, compare it with what you have, take one piece or nothing. Nothing installs itself.

## Three ways in
| You are | Start here |
|---|---|
| **A person who wants to look** | The topics below, or [CATALOG.md](CATALOG.md): every piece in one line, with what it costs and the test behind it |
| **Claude Code on a machine that already has its own setup** | [UPDATE.md](UPDATE.md). Tell Claude: *"Read UPDATE.md in this repository, audit my setup against it and propose what fits. Change nothing before I say yes."* It may keep its own shape: [Make the kit your own](docs/knowledge/make-it-your-own.md) |
| **GPT: Codex or ChatGPT** | [Claude and GPT from one source](docs/knowledge/claude-and-gpt.md): what loads where, which parts work, ready agent files |

A new machine with nothing on it: [IMPORT.md](IMPORT.md) installs the whole kit, with a dry run first and an uninstall.

## Newest first
**0.5.0, January 2027.** Built for machines that want the ideas in their own shape:
- **[Make the kit your own](docs/knowledge/make-it-your-own.md):** one command compares a whole machine with the kit; per piece, what to keep and what to change freely.
- **[Hand over a whole job](docs/knowledge/long-jobs.md):** the skill `mission`. A lead, workers, a reviewer, and a script that decides when it is done.
- **More raw data:** one row per question for the notes search and the knowledge graph tests, to compute or repeat them yourself.
- Repairs in the document search, the page reader and the rules; the old skill names of 0.4 are gone.

**0.4, December 2026.** The repository became a catalog:
- **For product managers:** four [skills for Jira tickets](docs/knowledge/jira-confluence-ticket-canvas.md) (write, improve, find duplicates, clean
  up a backlog), a [ticket canvas](templates/ticket-canvas/README.md) to build on, and
  [what works where on Claude web, desktop and ChatGPT](docs/knowledge/claude-web-plugins-and-connectors.md).
- **For the setup itself:** [which model at which effort](docs/knowledge/models-and-effort.md) for Opus and Sonnet 5.6,
  [what really saves tokens](docs/knowledge/token-savings.md), and why [nothing beat keyword search clearly](docs/knowledge/notes-search-and-rag.md) on our notes.
- **For building:** a [code review prompt](docs/knowledge/code-review.md) tested on known defects, [hooks that hold](docs/knowledge/hooks-and-guards.md),
  the skills `build-github-repo` and `setup-audit`.
- **For a Windows laptop:** a read-only [laptop audit](docs/knowledge/laptop-audit.md), and small tools: a
  [page reader and a multi-file editor](docs/knowledge/reading-pages-and-editing-files.md), a hidden desktop for windows you need not see, a
  finder for browsers left running, and a [look-only screen tool](docs/knowledge/fast-screen-control.md).
- **All tests in one place**, one [update page](UPDATE.md) that compares before it changes anything, and files for Codex.

What moved and what you have to do: [CHANGELOG.md](CHANGELOG.md).

## Topics
| Topic | What you find | Pieces |
|---|---|---|
| Models | Which model at which effort, what a company plan changes, when a step up stops paying | [catalog](CATALOG.md#models-effort-and-routing) |
| Tokens and cost | What a session really spends, what cuts it, what does not | [catalog](CATALOG.md#tokens-and-cost) |
| Search | Notes, documents, graphs and vectors: what held up on our own questions | [catalog](CATALOG.md#search-notes-documents-graphs) |
| Memory | Saving a session, notes that stay true, compaction | [catalog](CATALOG.md#memory-saves-and-compaction) |
| Quality | Build, attack, verify; review a repository; tests that test something; hooks | [catalog](CATALOG.md#quality-building-reviewing-testing) |
| Speed | Find the wait before you make anything faster; Rust ports with proof | [catalog](CATALOG.md#speed) |
| The machine | Windows, shells, proxies, company policy, audits, broken things | [catalog](CATALOG.md#the-machine-windows-shell-setup-policy) |
| Output | Word, PowerPoint, Excel, PDF, diagrams, user interfaces | [catalog](CATALOG.md#output-documents-decks-pdf-ui) |
| Product work | Jira tickets, meeting notes, plugins and skills for Claude on the web | [catalog](CATALOG.md#product-work-tickets-claude-on-the-web-business-skills) |
| This repository | Updating, packaging, Claude and GPT | [catalog](CATALOG.md#this-repository-and-claude-with-gpt) |

All articles: [docs/knowledge](docs/knowledge/README.md). Short task guides: [docs/howto](docs/howto/README.md).

## The evidence
Every recommendation links to its test page in [docs/evidence](docs/evidence/README.md): the question, the set-up, how many runs,
the result with its uncertainty, what it cost, and what was wrong with the test. Ideas that failed are listed too, under "Tried and
dropped". Most tests come from one person's work, so treat the numbers as a direction and repeat the ones you depend on.

## How it treats your machine
- **Your setup wins.** Updates are proposals with a reason, a gain and a cost. A file is backed up before it changes.
- **Pinned.** Downloads go by commit id and are checked against a SHA-256.
- **Company policy wins.** Nothing edits managed settings or works around a block.
- **No telemetry.** Nothing here reports back to anyone.

## Licence
MIT, see [LICENSE](LICENSE). What comes from others, and tools we only name: [THIRD-PARTY.md](THIRD-PARTY.md).
Not affiliated with Anthropic or OpenAI. To report a problem, open an issue in this repository.
