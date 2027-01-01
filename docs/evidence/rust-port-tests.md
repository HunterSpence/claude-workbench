---
title: Tests of porting Python and JavaScript to Rust
topic: speed
summary: Two porting tools (rust-anything and fast-anything) head to head on four programs, three full ports by agents, how good their own checks are, and where a Rust port pays or does not.
status: current
tested: 2026-11-29
applies_to: [claude-code, codex]
---
# Rust port tests: two porting tools head to head, and where a port pays

The short version and the decision table are in [speed](../knowledge/speed.md#when-rust-pays-and-when-it-does-not). The method is the `rust-port` skill (`extras/skills/rust-port`); its
`LOG.md` holds the same error log in short form. Results as numbers: [`data/rust-port-tests.csv`](data/rust-port-tests.csv).
Figures marked [M] are one party's own runs (tier R0: nobody else has repeated them); [S] marks a public source read for this page; "research summary" marks figures carried over from a web research pass and
not read again here (plausible, not checked). Tool versions are those of November 2026; both tools have moved on since.

## The questions
1. Are rust-anything and fast-anything redundant?
2. Can they be combined?
3. Would rebuilding a production Postgres database in Rust make it faster?
4. Would rebuilding a RAG pipeline or a knowledge graph in Rust make it faster?

## Answers
- **Not redundant: complementary.** rust-anything ports bigger units (classes, methods, more languages) and has the
  stricter gate (fmt, clippy with warnings as errors, no unsafe, tests not reduced, no recorded literals, a size cap, no
  panics where the original errors, an audit log of every gate). fast-anything is faster for small functions called
  often and for big results, and it samples real calls across the whole run [M1] [M2].
- **Combined: yes, through one pure Rust core.** Write the logic once as a plain crate (`&str`/`&[u32]` in, plain types
  out) and wrap it per engine; the same core in both engines is a free second checker (one md5-identical core passed
  3045/3045 held-out cases in both) [M2]. Neither tool's own check is good enough alone, so the skill adds whole-run
  sampling, a held-out set, a mutation score and coverage of the original.
- **Postgres: no.** The time went to backups, a polling monitor and one query plan; every lever is an index, a
  precomputed table or a schedule [M13].
- **RAG or knowledge graph: no.** Quality comes from a reranker and OR-matching keyword queries; the one slow search was
  app boot, fixed in Python [M12].
- Rust paid only for CPU-heavy pure functions on the production path. Most measured waits were model time, network and
  I/O, where a port cannot help.

## Tools tested
- rust-anything 5.0.2, built from reviewed source 7ab3a5b (`cargo install --path <clone> --locked`, about 1 min with
  MSVC). No HTTP client crate, `unsafe_code = forbid`; a skill scan rated it LOW with 0 findings. Its `setup` was never
  run: it writes `~/.claude.json` and `~/.claude/skills/rust-anything` and adds itself to Codex, Cursor, Gemini CLI and
  OpenCode [S1].
- fast-anything 0.9.0, CLI built from reviewed source e3d8635 (the prebuilt binary was never run). The CLI makes no
  network calls; it runs local compilers and the app and records calls through a sitecustomize hook. Claude Code
  plugin installed with auto-update OFF (an unreviewed `.mcp.json` change would run at session start); a skill scan
  found 0 issues [S2].
- cargo-mutants 27.1.0; Rust stable-msvc (rustc 1.100.1) with Visual Studio 2022 Build Tools (MSVC 14.44); Python 3.13
  with hypothesis and coverage.py; Node 24.
- Before filing the upstream issues, both findings lists were re-checked against rust-anything main d7ce3b8 and
  fast-anything 0.9.1 c3e3dc5: `PER_FUNCTION = 1000` and the serde_json Python bridge were still there, and `sys` was
  still in fast-anything's I/O module list.

## Test 1: fast-anything on a Lua syntax checker's tokenizer
- Subject: `tokenize` of a Lua syntax checker; workload 30 real and broken scripts (9.6 MB). Run first on a Linux
  machine at low priority, then on the Windows PC [M3].
- Scan: `tokenize` 67.5% total / 29.1% self on Linux, 68.1% on Windows; `check` refused (`sys.setrecursionlimit` counted
  as global state / I/O); `_Parser.__init__` refused (a method) [M3].
- Inputs: 274 cases (24 recorded + 6 held out + 44 edge + 200 derived). Gate: `verify` 274/274; independent
  equivalence 30/30 `tokenize` + 30/30 `check` (9.18M tokens) + 15/15 edge cases; a planted off-by-one made `verify`
  fail and `enable` refused the failing port; the restored build was byte-identical [M3].
- Speed: Linux per call 239 -> 67 ms (3.5x), end to end median 12.9 -> 6.4 s (2.0x); Windows per
  call 171 -> 38.5 ms (4.4x), end to end median 5.82 -> 2.62 s (2.2x) [M3].
- Verdict: works for a CPU-bound pure function. Not applied: the host app's main scan never calls it (0% of 4.3 s under
  cProfile) and its validation gate calls it once per run, about 0.3 s on a 3 MB script. On Windows a locally built
  `.pyd` loads only with application control (Smart App Control) off; with it on, the CodeIntegrity log showed python
  refusing unsigned extension modules.
- Quirks found: `verify` on an enabled port silently disables it; mismatch diffs are truncated at the same prefix;
  recordings take about 400 MB for 30 calls; the swap block falls back to Python silently on ImportError.

## Test 2: rust-anything on the whole Lua syntax checker
- Subject: `check` of the same checker, same 30 scripts [M4].
- `profile` ranked the right unit: `check` 97% (tokenize 66% inside it). `go` bridged it (PyO3), captured the 30 real
  calls, recorded 42 cases and wrote TASK.md. An `implementer` wrote the whole tokenizer and parser in safe Rust (1113
  lines for 454 Python lines): first diff 42/42, gate passed, 14 min [M4].
- Speed: `check()` 4.89 -> 0.11 s for the 30 calls (43.7x; the tool's bench said 43.9x); end to end median wall 4.98 ->
  0.22 s (22.6x), A/A spread 1.7% [M4].
- Equivalence (own harness, pristine original against the switched-on module, Rust load asserted): workload 30/30,
  held-out 423/423 (mutations of the small real scripts plus grammar, nesting and line-ending edge cases; about 40
  distinct error messages). With the held-out set added through `record --inputs`: tool diff 466/466, gate passes [M4].
- Planted bugs: column +1 -> tool diff 23/42, gate fail, harness 12/30. Nesting limit `>` -> `>=` -> tool diff still
  42/42 (missed); the gate failed only through the agent's own unit test; harness 407/423; after the held-out set was
  added to the recording, tool diff 450/466 [M4].
- Weak spots: the default recording's 12 generated cases for an unhinted str parameter were all non-string junk
  (TypeError); a str holding a lone surrogate raises ValueError in the generated bridge where the original returns a
  result; after `enable` the recording reads "stale" until `record` runs again; while switched on, rebuilding an edited
  port goes live with no gate (a planted bug served 12/30 wrong answers) [M4].
- Good: `record` sets the kill switch, so an enabled unit records the original, not the port; every gate is logged.
- Verdict: the preferred engine for a whole CPU-bound unit (bigger unit, cheaper bridge for small values, stronger gate).

## Test 3: controlled head to head, the same code through both tools
| subject | rust-anything | fast-anything | takeaway |
|---|---|---|---|
| a Lua syntax checker, whole `check` (30 scripts) | 43.7x per call, 4.98 -> 0.22 s end to end | refuses: methods, and `setrecursionlimit` counted as I/O | rust-anything for whole units |
| the same checker's `tokenize` (900k tuples out) | 42/42 and gate passed, but 1.6x SLOWER; its own bench refused to switch it on (lexer ~7 ms, building and converting the JSON values ~700 ms) | 4.4x per call, 2.2x end to end | a big result costs more in the JSON bridge than the work |
| a translation-string validator (110,751 calls), one md5-identical Rust core in both crates | 0.99 us/call | 0.68 us/call (Python 10.96 us); end to end 1.28 -> 0.08 s (fast-anything) / 0.11 s (rust-anything); held-out 3045/3045 in both | fast-anything for small frequent calls |
| a JS page-overlap scorer over 73 live web pages | 115 -> 68 ms | 115 -> 42 ms | 7 MB of arguments cross into Rust per call |
All rows [M1] [M2].

### Can the tools' own checks be trusted? (validator core, 12 hand-planted bugs, 94 viable cargo-mutants mutants) [M2]
| case set | planted bugs caught | mutants caught |
|---|---|---|
| rust-anything's own recording (1,209 cases) | 0/12 | 32% |
| fast-anything's own recording | 2/12 | 66% |
| rust-anything fed fast-anything's samples | 1/12 | not run |
| held-out set (alone, or with the samples) | 9/12 | 95% |
| union of every set | 9/12 | 95% |
| the skill's sampler v1 / v2 (mined literals) / v3 (hypothesis `from_regex` examples, argument cross-pollination) | not run | 77% / 81% / 93% |
- rust-anything keeps the FIRST 1000 distinct calls per function (`src/from_tests.rs` `PER_FUNCTION`, no option). The
  first 2,097 calls of this workload came from one data source, so all 1000 captured calls did; fast-anything samples
  500 across the run (every 5th held out) plus edge and derived cases [M2].
- Coverage of the ORIGINAL (`equiv.py --coverage`): rust-anything's recording reached 52% of `validate`'s lines, the
  sampler 100%; the Lua checker's held-out set 97% (the misses named) [M2] [M4].
- Both tools compare exceptions by TYPE only; cargo-mutants found surviving mutants that changed only TypeError text.
  `equiv.py --messages` compares the text.
- JS: both tools picked the right function; rust-anything recorded 1 real call (20 identical calls deduplicated),
  fast-anything 20 identical copies. The port took 51 min and 5 gate rounds (the first failed the size cap: 394 > 383
  lines after rustfmt); Unicode 17 vs 18 tables; a lone surrogate became U+FFFD in both ports (a known diff) [M1].
- The mutation gate's `--fast` generated replay test: 1.4 s per mutant against minutes on the tool path (a release + LTO
  rebuild and a multi-MB diff per mutant) [M2].

## Tests 4 to 6: the skill run end to end by agents given only the skill
Each agent got the skill and a copy of the code. A held-out set the agent never saw was run on its port afterwards.

| subject | engine | inputs | gates | speed | verdict |
|---|---|---|---|---|---|
| a translation-string validator, from scratch [M5] | fast-anything (small and called 110,751 times) + a pure Rust core (273 lines, Unicode tables generated from CPython 3.13) | its workload, sampled and derived; our held-out set | `verify` 800/800; mutation 98% of 259 (4 missed, each argued equivalent); held-out 3045/3045 with messages; 100% of the original's lines and 0 missed branches; a 23.4M-probe sweep of every code point, 0 mismatches; undo byte-exact | 1.432 -> 0.179 s median of 5 (8.0x) | passed in 66 min |
| a language detector inside a static archive scanner [M6] | fast-anything + a pure Rust core | the survey workload; our multilingual held-out set | mutation 99% of 288; own cases 52,312/52,312; held-out 50136/50136 under 2 hash seeds | survey 29.77 -> 18.06 s (1.65x; 16x per call; reading the archives stays) | passed in 81 min, then shipped |
| a Lua syntax checker, whole class [M7] | rust-anything | 30 scripts as workload; held-out 1,557 cases (1,074 from 219 real scripts it never saw, 60 legacy-byte and lone-surrogate cases through its wrapper, 423 earlier) | tool gate 121,599/121,599; mutation 100% of 446 after two input rounds (82% sampled only, then 96%); `equiv` 131,067/131,067 with messages and 8 hash seeds; held-out 1,557/1,557; wrapper 462/462 surrogate and 35/35 type cases | 4.85 -> 0.18 s checked time (27x); 4.92 -> 0.29 s process wall (17x) | passed in 132 min; NOT shipped (Test 8) |

### Test 4b: shipping the language detector to its live repo [M8]
- `fast-anything build` in a fresh worktree said "nothing ported yet": it needs `.fast/state.json`, which holds the
  scratch paths of the port run. Fix: the port ships its own `gen/build.py`.
- The stable-ABI `.pyd` LOADED on Python 3.11 (Unicode 14.0) and would have answered from Unicode 15.1 tables. Fix: a
  `UNIDATA_VERSION` guard in the module init (3.11 now falls back, checked).
- The tables also embed the module's own word lists. Fix: a repo test regenerates the tables and compares them, then
  compares port and original on generated cases; one planted stopword failed both tests.
- Gate 3 in the worktree 55,439/55,439; the repo's tests 150 passed / 43 skipped with the port on and off; the live
  survey 30.99 -> 18.72 s, JSON and Markdown output identical.
- Determinism fix in the original, in its own change: its ties and the survey's encoding totals followed set order
  (`max` over a set of str: 9 of ~21k derived inputs). Sorted both: 0 of 55,448 inputs seed-dependent across 8 seeds,
  still 55,448/55,448 equal to the port (which already broke ties alphabetically), survey outputs byte-identical across
  seeds.

### Test 5b: the sampler, version by version (validator core, 259 mutants, no hand-built cases) [M9]
| version | what it added | mutants caught | missed |
|---|---|---|---|
| v3 | hypothesis regex examples, argument cross-pollination | 91% | 22 |
| v4 | one class per set of message kinds (9 classes instead of 2), 5% wrong-type arguments, Unicode table edges | 95% | 13 |
| v5 | specials beside random literals (none landed inside a token: 0 of 27,335 cases) | 95% | 13 |
| v6 | each special at every position inside the code's own regex tokens (all 5 repr arms killed) | 97% | 8 |
| v7 | the same literal in both strings, random near misses | 98% | 6 |
| v8 | near misses from the 3 shortest examples at every position | 98% | 4, all equivalent |
v8 caught every killable mutant (253/253), as many as the from-scratch agent's hand-built held-out and boundary sets;
the port matched the original on all 39,084 cases of the final set [M9].

### Test 5c: the JavaScript twins [M10]
`sample_calls.mjs` and `equiv.mjs` (a `module.registerHooks` binding swap, V8 block coverage): from ONE real call of the
page-overlap scorer, sub-map derivation built 987 cases; 987/987 on both ports, 41/41 V8 blocks reached. Later checks:
CommonJS and TypeScript modules (Node 24 strips the types) both work.

## Test 7: where the skill applies (each candidate measured before any port)
| target | where the time goes | verdict |
|---|---|---|
| a language detector in a static archive scanner's survey [M8] | CPU inside the function | port it: shipped, live survey 30.99 -> 18.72 s |
| a translation-string validator [M5] | CPU, small and frequent calls | port it: 8.0x end to end |
| a Lua syntax checker [M7] | CPU, but only on a fallback path (lupa runs first) | ported and proven, not shipped: it would speed up nothing |
| a Lua tokenizer with a big result [M1] | the bridge converting 900k tuples | move the unit outward (the whole checker: 43.7x per call) |
| a JS page-overlap scorer [M1] | 7 MB of arguments crossing into Rust per call | 2.7x (fast-anything) / 1.7x (rust-anything) only; keep the data in Rust across calls |
| a static archive scanner [M11] | mostly file I/O: about 35% of a 10.2 s scan re-opening files already extracted; CPU spread thin, no function near 20% | not a Rust job: read each extracted file once (Python, about 3 s saved) |
| a markdown knowledge-base search CLI over Basic Memory [M12] | app boot per call (CLI, migrations, sync, file watcher, the embedding model) | not a Rust job: fixed in Python (below) |
| a production Postgres database [M13] | backups, a polling monitor, one query plan | no Rust lever (below) |

## Test 8: the production-path check
The Lua checker port (17x, every gate green, 1,557/1,557 held-out) is NOT shipped. Its host app runs real Lua 5.3
through lupa (C) first and the Python checker only when lupa is missing; lupa is installed wherever the app
runs. The test workload called `check()` directly, so no gate could see it. Rule added to the skill: find every caller
and prove the unit runs on the production path before porting.

## Test 9: the markdown knowledge-base search CLI over Basic Memory [M12]
- The first estimate assumed a keyword search: about 6 s per search warm, a direct SQLite read guessed at 0.2 s. Basic
  Memory 0.24.1 runs every query without uppercase AND/OR/NOT as HYBRID (FTS + vector), so the honest floor for a plain
  query is the embedding model.
- Fast path (Python, no Rust): plain and link queries 5.3 -> 2.4 s (Basic Memory's own SearchService and plain
  formatter in a lean child under its own interpreter); AND/OR/NOT (keyword only) 4.3 s -> 75 ms (stdlib sqlite3 FTS5);
  every other shape falls back to the original command. stdout and exit code byte-identical on 509/509 recorded
  queries; the database opened read-only and immutable, with its files unchanged after the runs.
- Lesson: find the mode the tool actually runs (read its source) before quoting a floor.
- Third-party gotchas: Click/Typer expand `~`, `$VAR`, `%VAR%` and globs in argv on Windows before the CLI parses them
  (a wrapper must replay `click.utils._expand_args`); sqlite `mode=ro` alone still creates `-wal`/`-shm` beside a
  WAL-mode database, and only `immutable=1` (while the WAL is empty) opens nothing; Basic Memory 0.24.1 prepends
  `permalink:` frontmatter to every indexed `.md` that has none (keep raw source files as `.txt`); its incremental
  `reindex --search` keeps the rows of deleted or renamed files and only a full reindex drops them; keep its
  `auto_update` off and pin the version.

## Test 10: rebuild a production Postgres database in Rust? [M13]
No Rust lever: the measured time went to backups, a polling monitor and one query plan; fix by an index, a precomputed
table or a schedule change. A Rust rewrite of the server would not touch any of them. The check was read-only
(pg_stat_statements, then `EXPLAIN (GENERIC_PLAN)` through psql as a read-only role, because a Postgres MCP tool's
validator rejected EXPLAIN on queries that call the database's own SQL functions), and nothing was changed.

Rust reaches Postgres only as extensions: ParadeDB `pg_search` for full-text search, pgrx or PL/Rust for CPU-bound
functions; the Rust rewrite pgrust is not production-ready. Other levers: indexes found with pg_stat_statements and
EXPLAIN, pgvector iterative index scans for filtered vector search, a major-version upgrade, pooling only when
connections churn, and pg_duckdb for heavy reports (research summary).

## Test 11: rebuild a RAG pipeline or knowledge graph in Rust?
No, it is not where the time or the quality goes. Research summary: quality comes from a reranker (nDCG 0.71 -> 0.79
in one study) and OR-matching keyword queries (all-terms FTS5 returned nothing for 61-95% of real queries in one
study); Tantivy is 20-57x faster than SQLite FTS5 at ~57k documents with the same quality; Rust embedders gave no gain
with a GPU; graph stores were the lowest priority. Measured: a direct SQLite FTS5 search over a markdown knowledge base
takes about 0.2 s, mostly process start, so Tantivy would save nothing a person feels; the slow search was the Basic
Memory CLI at 5.3 s, and that was app boot (Test 9) [M12].

## Test 12: collateral damage, and the kit copy of the tools
- Builds on every core can starve lower-priority background processes on the same machine; run the build and the
  mutation gate at idle priority, at most 2 builds at once.
- The kit copy of `extras/skills/rust-port/tools/selftest.py`: 24/24 checks with Python 3.13, coverage, hypothesis and cargo in 37 s;
  `--no-cargo` in about 3 s. Hiding hypothesis fails 2 checks ("same literal in both strings", "equiv finds the planted
  bug"), hiding coverage fails 1 ("equiv reports coverage"); a Python 3.11 with neither failed 3 [M14].

## Errors found, and how the skill now handles each
1. rust-anything records the first 1000 calls and misses whole input classes: a whole-run reservoir sampler per outcome
   class, one class per enum-like result value or per set of message kinds.
2. Both tools compare exception types only: `equiv.py --messages`.
3. The JSON bridge made a big-result port 1.6x slower than Python: pick the outermost unit with SMALL arguments and result.
4. fast-anything refuses methods and `sys.*` calls: rust-anything for class-based units.
5. Lone surrogates: rust-anything's bridge raises ValueError, and a fast-anything port turned one into U+FFFD and reported
   a fake problem: read code points, or a wrapper that hands such arguments to the original (462/462 and 35/35).
6. Both tools fall back to the original silently on ImportError: `equiv` fails when the port did not load.
7. A rebuilt rust-anything port goes live with no gate, and `verify` on an enabled fast-anything port switches it off:
   never build an unverified edit in a live crate; run `status` after `verify`.
8. The mutation gate hung on a looping mutant, one test grew to 10.8 GB, a rerun reused the last mutant's stale build
   (`copy2` kept old mtimes; now `copyfile`) and deep paths hit MAX_PATH (every mutant unviable at a 0% score):
   per-mutant timeout (4x the warm baseline, tree kill), a 3 GB job-object cap per process, a short `%TEMP%\rpmg-*`
   folder, a stop after 8 unviable mutants in a row.
9. A 91% score passed with five repr() arms never reached: read every MISSED line, count the cases that reach it, build
   the input it needs.
10. A profiler inflated a small frequent function (63% under cProfile, 44% timed): the sampler prints the timed share.
11. The original itself answered differently per hash seed: `equiv --seeds`, then fix the original in its own change.
12. Workloads started with `python -I` never loaded the sampler hook: the sampler drops `-I`/`-S`/`-E`/`-s` and fails
    loudly when the hook did not run.
13. A backtracking regex hung the boundary pass for 414 s: each pattern runs in a child killed after 20 s (the same run
    finishes in 32 s).
14. Helpers receiving a 4 MB argument per token stalled the sampler: big calls keep 20 a class over 256 KB.
15. `node:readline` split JSON lines at a raw U+2028: `equiv.mjs` splits on `\n` only.
16. The JS sampler's first run tried to write ~1.7 GB (every derived case kept the whole 7 MB page map): distinct calls
    only, arguments over 256 KB cut to 2-6 members, streamed output.
17. An unquoted Windows shell broke a node path with a space, and an ASCII-only port (`[a-z]` for `\p{L}`) passed:
    direct spawn, and edits that strip a whole character class (U+0130, whose lowercase is two characters, included).
18. Node caches CommonJS by file name (a `?query` does not reload it): `equiv.mjs` requires it twice with the cache
    entry dropped.
19. `fast-anything build` needs the port run's scratch state: every port ships its own `gen/build.py`.
20. A stable-ABI extension loaded on Python 3.11 (Unicode 14.0) and would have answered from 15.1 tables: a
    `UNIDATA_VERSION` guard, and a regenerate-and-compare repo test; a planted edit must fail both.
21. Builds on every core can starve lower-priority background processes on the same machine: run the build and the
    mutation gate at idle priority, at most 2 builds at once.
22. A fully gated port sat on a fallback path: prove the unit runs on the production path before porting.
23. A speed floor was promised from the wrong mode (0.2 s for a search that runs hybrid): read which mode the tool runs,
    from its source, before estimating.
24. The skill's own trap "Rust `is_whitespace` excludes U+0085" was false (only U+001C-U+001F differ from Python's
    `isspace`): corrected.
25. Application control refused locally built extension modules: on a managed laptop that is a policy block; stop and
    ask IT.
26. `rust-anything setup` writes other agents' configs and an MCP server: never run it.

## Test 13: the lever Test 7 found, built in Python
The speed audit of the static archive scanner found the same few hundred extracted files opened again and again by
separate checks. CPU was spread thin, so the lever was Python file handling, not a Rust port. Built: a read-once cache per
extracted folder (a file up to 8 MB is held after its first read, at most 40 MB per folder; bigger files stream as before).
- File opens on an 11 MB archive: 1,968 before, 1,121 after; paths opened more than once: 737 before, 58 after.
- Wall clock, best of 5 alternating runs at low priority: 7.06 s (range 7.06-7.32) before, 6.45 s (6.45-6.55) after,
  about 9% faster.
- Peak memory: at most 41 MB more (a 74 MB archive); flat on 243 MB and 497 MB archives.
- Same answers: 92 inputs (87 archives, 3 decoded folders, 2 non-archives) gave byte-identical reports with only the
  timing lines removed. That needed a fixed `PYTHONHASHSEED` and the external syntax checker switched off, because two
  runs of the unchanged code already differed without them.
- Lesson: the profile put about a third of the wall clock in opens and reads; the fix recovered 9%. Quote the
  re-measured gain, never the share the profile suggested, and make the output deterministic before comparing it.

## Similar tools found
- No published tool beat rust-anything and fast-anything; the others found were prose skills or transpilers
  (depyler). None has whole-run sampling, coverage of the original or a mutation score: those are what the skill adds.
- The research behind the gates: a re-test of eleven LLM-based C-to-Rust translators found 86 defective translations
  that their own checks passed, 81 of the 86 never compared on an exposing input [S3]; an adversarial agent setup whose
  checker runs a differential fuzzer improved correctness by up to 36.7% over a coverage-driven test-generation
  baseline (ACToR) [S4].
- Bridge cost: moving a Rust bridge from serde JSON to pythonize made a 4 MiB payload 82.3x faster [S5]; passing complex
  structs from Rust to JS through napi raises the same cost question [S6]. Return buffers (numpy `into_pyarray`, Arrow,
  napi `Buffer`), batch the calls, `intern!` repeated keys.
- Next to try, untested: crossfuzz (one coverage bitmap shared across Python, JS and Rust) and HypoFuzz.
- Building blocks used: PyO3, cargo-mutants, hypothesis, coverage.py, lupa, Basic Memory; for Postgres ParadeDB
  `pg_search`, pgrx, PL/Rust, pgrust, pgvector, pg_duckdb; for search, Tantivy.

## Upstream issues filed
- rust-anything: https://github.com/erkamyaman/rust-anything/issues/1071 (`go` keeps the first 1000 calls per function),
  https://github.com/erkamyaman/rust-anything/issues/1072 (ports with large results run slower: the serde_json
  conversion dominates), https://github.com/erkamyaman/rust-anything/issues/1073 (`diff` and `gate` compare errors by
  type only), https://github.com/erkamyaman/rust-anything/issues/1074 (stale note after `enable`, `map` misses units
  bridged by `go`, `$map` marker collision, lone surrogates in Python bindings) [S7] to [S10].
- fast-anything: https://github.com/EL4CTEO/fast-anything/issues/176 (`sys.getrecursionlimit` / `sys.setrecursionlimit`
  classed as I/O), https://github.com/EL4CTEO/fast-anything/issues/177 (a JS Map argument typed `serde_json::Value`
  arrives as `{}`), https://github.com/EL4CTEO/fast-anything/issues/178 (`verify` after `enable` silently switches the
  app back to the original) [S11] to [S13].

## Not tested
rust-anything's own `fuzz`; ports in Go, Ruby or Java; validator inputs of 1 MB or more; the knowledge-base search fast
path while a Basic Memory writer is running (it falls back by design).

## Measurements
- [M1] Head to head, both tools on the same units, end-to-end medians of three or more runs plus per-call timings · corpus a Lua syntax checker over 30 real and broken scripts (9.6 MB), a translation-string validator's full workload (110,751 calls), a JS page-overlap scorer over 73 web pages · n=one run set per unit and tool · tier R0
- [M2] Case-set strength on one shared validator core, hand-planted bugs and cargo-mutants mutants scored per case set · corpus a translation-string validator · n=12 planted bugs, 94 viable mutants · tier R0
- [M3] fast-anything end to end on the Lua checker's tokenizer, on a Linux machine and on Windows · corpus 30 scripts (9.6 MB) · n=274 verify cases, medians of the end-to-end runs · tier R0
- [M4] rust-anything end to end on the whole Lua checker · corpus 30 scripts plus a 423-case held-out set · n=42 recorded cases, 2 planted bugs · tier R0
- [M5] End-to-end run by an agent given only the skill, from scratch · corpus a translation-string validator, its workload plus a held-out set built separately · n=259 mutants, 3045 held-out cases, median of 5 timing runs · tier R0
- [M6] End-to-end run by an agent given only the skill · corpus a language detector inside a static archive scanner, a survey workload plus a multilingual held-out set · n=288 mutants, 50136 held-out cases under 2 hash seeds · tier R0
- [M7] End-to-end run by an agent given only the skill, rust-anything route · corpus a Lua syntax checker, 30 scripts as workload, held-out from 219 real scripts · n=446 mutants, 1,557 held-out cases · tier R0
- [M8] Shipping checks for the language-detector port in a fresh worktree, the live survey timed once each way · corpus the survey workload · n=55,439 gate-3 cases, 55,448 inputs over 8 hash seeds for the determinism fix · tier R0
- [M9] Sampler versions with no hand-built cases · corpus the shared validator core · n=259 mutants per version, 39,084 cases in the final set · tier R0
- [M10] JS sampler and equivalence twins · corpus one real call of a JS page-overlap scorer · n=987 derived cases, 41 V8 blocks · tier R0
- [M11] Profiled static scan · corpus real archives · n=one profiled run each · tier R0
- [M12] Search fast path against the original command, stdout and exit code compared byte for byte · corpus a markdown knowledge base over Basic Memory · n=509 queries · tier R0
- [M13] Read-only slow-query check with pg_stat_statements and generic plans through a read-only role · corpus a production Postgres database · n=every recorded statement · tier R0
- [M14] The kit copy of the tool self-test, with and without its optional packages · corpus a toy original with planted bugs as Python, ESM, CommonJS and TypeScript, and a toy crate · n=24 checks · tier R0

## Sources
- [S1] rust-anything README: install, setup, languages · https://github.com/erkamyaman/rust-anything · fetched 2026-11-29
- [S2] fast-anything README: install, agents · https://github.com/EL4CTEO/fast-anything · fetched 2026-11-29
- [S3] Re-Testing LLM-Based C-to-Rust Translations Against Their Original C (arXiv) · https://arxiv.org/abs/2611.23839 · fetched 2026-11-29
- [S4] Adversarial Agent Collaboration for Correctness Improvements of C to Safe Rust Translation, ACToR (arXiv) · https://arxiv.org/abs/2510.03879 · fetched 2026-11-29
- [S5] litellm pull request: use pythonize for bridge serialization · https://github.com/BerriAI/litellm/pull/38764 · fetched 2026-11-29
- [S6] napi-rs issue: fast way to pass complex structs from Rust to JS · https://github.com/napi-rs/napi-rs/issues/1502 · fetched 2026-11-29
- [S7] rust-anything issue: go keeps the first 1000 calls per function · https://github.com/erkamyaman/rust-anything/issues/1071 · fetched 2026-11-29
- [S8] rust-anything issue: Python ports with large results run slower than the original · https://github.com/erkamyaman/rust-anything/issues/1072 · fetched 2026-11-29
- [S9] rust-anything issue: diff and gate compare errors by type only · https://github.com/erkamyaman/rust-anything/issues/1073 · fetched 2026-11-29
- [S10] rust-anything issue: small findings · https://github.com/erkamyaman/rust-anything/issues/1074 · fetched 2026-11-29
- [S11] fast-anything issue: sys recursion-limit calls classed as I/O · https://github.com/EL4CTEO/fast-anything/issues/176 · fetched 2026-11-29
- [S12] fast-anything issue: a Map argument arrives in the port as an empty object · https://github.com/EL4CTEO/fast-anything/issues/177 · fetched 2026-11-29
- [S13] fast-anything issue: verify after enable switches the app back to the original · https://github.com/EL4CTEO/fast-anything/issues/178 · fetched 2026-11-29
