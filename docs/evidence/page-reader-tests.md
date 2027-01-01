---
title: Page reader and multi-edit tests
topic: machine
summary: Tests behind the Rust page reader and the exact multi-edit tool. HTML to text recall, main-content extractors (trafilatura, defuddle, readability), tokens of one search against a whole page, speed, safety tests, and how often agents wrote such scripts by hand.
status: current
tested: 2026-12-23
applies_to: [claude-code, codex]
---

# Page reader and multi-edit tests

Read with [reading pages and editing files](../knowledge/reading-pages-and-editing-files.md). Tokens are estimated as characters divided by 4.

## 1. Why we built them: what agents wrote by hand
**Question.** Which small programs do our agents write again and again? **Set-up.** We counted the tool calls of 31 days in our session records: 113,950 calls,
December 2026, one person's use.

| Written by hand | Count | Cost and faults |
|---|---|---|
| Python scripts to edit files | 6,104 | about 3.3 million output tokens; 10% failed; 33% never checked that the old text was there |
| Commands that turn HTML into text | 5,029 | about 1.1 million output tokens |

**Verdict:** both worth a tool. **Weak point:** the counts come from pattern matching over commands. We have no count from after the change, so
the saving is an expectation, not a result.

## 2. Does the text survive
**Set-up.** 20 real pages that our sessions had read (news, documentation, shops, forums, law, a journal). For each we marked by hand which blocks of text must be
kept. "Kept" is the share of those characters found in the output. December 2026. Data: [text-extractors.json](data/text-extractors.json).

| Arm | Kept, mean | Median | Pages with 90% or more | Pages under half | Words outside the main text | Tokens, all pages | Median time |
|---|---|---|---|---|---|---|---|
| All text, line by line | 1.00 | 1.00 | 20 | 0 | 22% | 202K | 16 ms |
| trafilatura 2.4 | 0.78 | 0.91 | 11 | 3 | 6% | 109K | 100 ms |
| trafilatura 2.4, favour recall | 0.79 | 0.92 | 12 | 3 | 6% | 125K | 75 ms |
| defuddle 0.19.13 | 0.85 | 0.92 | 13 | 2 | 2% | 137K | 986 ms |
| readability 0.6 + turndown | 0.77 | 0.91 | 10 | 5 | 1% | 136K | 738 ms |
| resiliparse 2.1, main content | 0.79 | 0.95 | 13 | 5 | 3% | 127K | 10 ms |

- **Verdict:** keep the whole text and search in it. Every "main content" extractor lost more than half of at least two pages, without a warning. They fail on
  forums, shops and app pages; on plain articles they are good.
- **What was wrong with the test:** the marked blocks were cut from the full text, so an arm that keeps everything scores 1.00 by construction. The test shows
  what the extractors lose, not that "all text" is better reading. 20 pages, one person marking.

## 3. The shipped reader
**Set-up.** The source in `tools/page-reader`, release build, on the same 20 saved pages. 200 facts: ten random marked lines of 13 to 199 characters a page, each asked for
with `-f` and default settings. 23 December 2026. Data: [page-reader-20-pages.json](data/page-reader-20-pages.json).

| What | Result |
|---|---|
| Marked text kept | 1.00 on every page |
| Tokens of the whole page | median 5,726 (2,026 to 49,798) |
| Tokens with no options (the first 8,000 characters) | median 2,058 |
| Tokens of one `-f` search | median 220 (179 to 2,413) |
| Facts found by that search | 199 of 200 |
| Time for a whole page, program start included | median 9.8 ms (8.7 to 25.8) |

- So one question costs about 4% of the page. The searches used the exact words of the fact; a real question starts with a guess and may need two or three.
- An earlier number of ours, 17 tokens for one search, was the single line that held the fact, without the text around it. It is replaced by the 220 above.
- Saved files, so no network time. Two live pages also read correctly through Windows' own curl.

**Safety tests** (27 tests on Windows, a local server, no internet): only http and https; no user name in a URL; 10 kinds of redirect to an internal address refused; the
limit counts bytes after decompression; a cache entry of another address is never served; the cache and its temp files never lie in a shared folder; credential files are not read, also not through a
link or an odd spelling; `--save` never replaces a file; hostile HTML of 4 MB stays under 8 seconds.

**Not tested:** Linux and macOS (one more test checks folder rights there); a real company proxy with TLS inspection; Rust on a PC without Microsoft's build tools.

## 4. The multi-edit tool
13 tests: every mode; nothing written when one edit of several does not fit; Windows line ends and the byte-order mark kept; a file that stops parsing is
refused; a second write that fails puts the first file back; files outside the folder, links out of it, protected files and a too-wide working folder refused.

Defects found by reviews after its own tests were green, all fixed: a stray blank line in the old text put the edit in the wrong place and still reported
success; a new-text file could stay behind when the write failed. **Lesson:** a tool that writes files needs a second reader who attacks it.
**Not measured:** tokens or time against several single edits.
