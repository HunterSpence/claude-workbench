---
title: Reading pages and editing files
topic: tokens
summary: How we read web pages, saved HTML and PDFs for few tokens (a Rust page reader that returns only the matching passages) and make many exact edits in one call (multi-edit), with design, safety, tests and savings.
when: You need exact words from many pages, or make five or more edits at once.
status: current
tested: 2026-12-23
evidence: docs/evidence/page-reader-tests.md
applies_to: [claude-code, codex]
take:
  - tools/page-reader/
  - tools/multi-edit/
---

# Reading pages and editing files

## In short
- Ask a page a question instead of reading it. One search with `page URL -f "words"` returned about 220 tokens; the whole page had about 5,700.
- Keep the whole text on your side and search in it. "Main content" extractors silently lost half of some pages.
- Many small edits belong into one all-or-nothing call, not into a fresh script each time.
- Before you add either tool, look at what is built in: WebFetch and Edit cover the simple cases.

## What we do and why
In 31 days our agents had written 6,104 throw-away scripts to edit files (10% failed, 33% never checked that the old text was there) and 5,029 commands to turn
HTML into text: about 4.4 million output tokens in all. Two small tools replace both kinds.

| | Whole page | First 8,000 characters | One search |
|---|---|---|---|
| Tokens, median of 20 real pages | 5,726 | 2,058 | 220 |
| Time, program start included | 9.8 ms | not timed | 10.2 ms |

The search found 199 of 200 facts when asked with their own words ([details](../evidence/page-reader-tests.md)). We have not measured the saving over whole sessions.

## How it works inside
**The page reader** (`tools/page-reader`, Rust, four source files):
1. `net.rs` decides whether a URL may be read, then lets `curl` do the transfer. On Windows that is the system's own curl, which trusts the Windows certificate
   store, so it works behind a proxy that inspects traffic. Each redirect is followed by hand: resolve the name once, refuse internal addresses, and
   hand curl exactly the address that was checked.
2. A good answer stays in a cache for 30 minutes, so a second question to the same page costs no request. The cache folder is yours alone; if it is not, the reader works without one.
3. `html.rs` turns HTML into text in one pass without building a tree: every block element starts a line, table cells are joined with a bar, scripts and styles
   are dropped. PDFs go through `pdftotext`.
4. `find.rs` prints the passage around each match: 200 characters before, 350 after, at most 10 a page, cut at word borders, overlapping ones merged.
5. Several sources are read in parallel, but never two at once from the same host.
6. It says what went wrong: `NOT THE PAGE` (refused, or a notice instead of the text), `SHORT PAGE` (probably filled by JavaScript), `NO MATCH ... in the HTML
   source` (try `--raw`). "Nothing found" and "could not read" must never look the same.

**The edit tool** (`tools/multi-edit/edit.py`, Python, one file):
1. It reads blocks from standard input: `=== file`, then `<<<` old text `>>>` new text. No quoting, no regular expressions.
2. The old text must occur exactly once, unless you say `all`. A miss names the closest line, usually a difference in spaces.
3. All edits to all files are worked out in memory first. If one does not fit, nothing is written. If a write fails, the files already written are put back.
4. A `.py`, `.json` or `.toml` file that parsed before must still parse. Line ends and the byte-order mark stay as they were.
5. It works only inside the current folder, never a drive root or the home folder, and refuses settings, start-up files, CI workflows, keys and `.git`. Reason: a shell command does not pass the permission rules and hooks of the
   Edit tool, so everything those protect must stay with the Edit tool.

**Rebuild the search idea in ten lines** if you may not install anything: fetch the page once into a scratch file as text with one line per block, then
use `Grep` on that file with a few lines of context. Most of the saving comes from this step, not from Rust.

## When it fits, when it does not

| Situation | Use |
|---|---|
| One question about one page | WebFetch: a small model reads the page and answers. The answer is a summary, not the wording |
| Exact words, numbers, dates; several questions to one page; many pages at once | the page reader |
| Pages that need a sign-in or JavaScript | [a browser tool](browser-automation.md) |
| Intranet pages for later use | the kit's `capture` plugin |
| One or two edits | the Edit tool |
| Five or more edits, or edits in several files that belong together | multi-edit |
| The same change in hundreds of places by a rule | a script or a codemod, with a test |

**Company PC.** The reader is source code: you need Rust, whose default Windows toolchain needs Microsoft's build tools, and an application policy may block a
program you built. Ask IT. The edit tool needs only Python.

## Take only this piece
1. Look: `Get-Command page, cargo, py` in PowerShell. Is another program called `page` there already?
2. Edit tool: copy `tools/multi-edit/` to a folder of your own. Check: `py -3 -m unittest discover -s <folder>` ends with `OK`.
   Then try it with `--dry` in a scratch folder.
3. Reader: copy `tools/page-reader/`, run `cargo test` (27 tests pass on Windows), then `cargo install --path .`. Check: `page https://example.com -f domain`
   prints one passage.
4. Tell the agent, in `CLAUDE.md` or `AGENTS.md`: "Read pages, saved HTML and PDFs with `page SOURCE -f "words"`. Make several edits at once with
   `<folder>/edit.py`; `--help` shows the format." Without that line it goes on writing its own scripts.
5. Undo: delete the folder and the line; `cargo uninstall page`.

**Managed laptop: ask first.** A page read by a shell command does not pass the company's `WebFetch` rules, and multi-edit does not pass
its `Edit` deny rules. Where such rules exist, use the built-in tools.

## With GPT / Codex
- The reader works the same: a shell command and a line in `AGENTS.md`.
- Skip multi-edit: Codex's own `apply_patch` changes several files in one call.

## Tried and dropped

| Tried | Result |
|---|---|
| Showing only the "main content" | the best of five kept 85% on average and lost over half of two pages |
| Running the edits through Rust as well | no reason: the time goes into the model, not into Python |
| An edit script without a list of protected files | it would have gone around the rules of the Edit tool |

## Known limits
- Text from JavaScript is missing; the reader warns when a page is short.
- Styled letters can split a word ("P arking"); the reader notes matches that appear when spaces are ignored.
- `Cargo.lock` holds the exact packages of the build we tested. Build with `--locked`; without it Cargo may pick newer ones that nobody has read.
- A page is data. The reader does not filter instructions hidden in a page.

**Sources:** our tests in [docs/evidence/page-reader-tests.md](../evidence/page-reader-tests.md).
