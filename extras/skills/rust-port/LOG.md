# rust-port: error log and evidence

The skill's memory. Every run appends one dated entry: unit, what went wrong, the fix (in SKILL.md or a tool). Never
delete an entry; a superseded fix gets a dated note under it. The full record of the original tests is the
note `rust-port-test-results.md` (kit `extras/notes/`, copied into the knowledge base as
`_shared/digests/rust-port-test-results.md`).

The entries below come from the original test rounds, in order, with the test subjects named by what they are.

## Why these gates (web research)
- A re-test of 11 LLM-based C-to-Rust translation systems (arXiv 2611.23839) found defective translations their own
  checks passed (86 in all); 81 of the 86 never compared the programs on an exposing input, 3 compared only part of the
  output. Hence: inputs that reach every path (coverage), checks that compare every output field (`--messages`), and
  planted bugs to score the check (mutants).
- An adversarial agent setup whose checker runs a differential fuzzer raised correctness by up to 36.7% over a
  coverage-driven test-generation baseline (ACToR, arXiv 2510.03879). Our stand-in: coverage of the original plus the
  sampler; crossfuzz (shared Python/JS/Rust coverage bitmap) and HypoFuzz are the next things to try, untested by us.
- A serde_json bridge is the slow part for big values: one 4 MiB payload went 82x faster with direct conversion
  (litellm PR 38764, pythonize); napi object conversion can cost more than the Rust work (napi-rs issue 1502). Return
  buffers (numpy `into_pyarray`, Arrow, napi `Buffer`), batch the calls, `intern!` repeated keys.
- Nothing published beats rust-anything and fast-anything; the rest are prose skills or transpilers (depyler). No tool
  has whole-run sampling, coverage of the original or a mutation score: those are what this skill adds.
- Postgres in Rust (research, then a read-only measurement): not a speed lever for a production database. pgrust is not
  production-ready; Rust reaches Postgres only as extensions (ParadeDB `pg_search`, pgrx). See SKILL.md section 0.
- RAG / knowledge graph: quality comes from a reranker (nDCG 0.71 -> 0.79 in one study) and OR-matching keyword queries
  (all-terms FTS5 returned nothing for 61-95% of real queries in one study); Tantivy is 20-57x faster than FTS5 at
  ~57k docs, which matters only once the FTS call itself is the wait.

## Head-to-head results
| program | rust-anything | fast-anything |
|---|---|---|
| Lua syntax checker `check` (30 scripts) | 43.7x per call, 4.98 -> 0.22 s end to end | refuses (methods, `setrecursionlimit` = I/O) |
| Lua `tokenize` (900k tuples out) | 1.6x SLOWER (JSON bridge) | 4.4x per call, 2.2x end to end |
| translation-string validator (110,751 calls) | 0.99 us/call | 0.68 us/call (Python 10.96) |
| JS page-overlap scorer (73 web pages) | 115 -> 68 ms | 115 -> 42 ms |

Own recordings on the validator (12 planted bugs / 94 mutants): rust-anything 0/12, 32%; fast-anything 2/12, 66%;
sampler + held-out 9/12, 95%. Coverage of `validate`: rust-anything's recording 52%, sampler 100%.

## Error log
- validator: rust-anything diff passed all 12 planted bugs (first-1000 capture) -> step 3 sampler.
- validator: fast-anything port mapped a lone surrogate to U+FFFD (`to_string_lossy`), reporting a fake "U+FFFD" problem -> read code points.
- validator: cargo-mutants survivors were repr() escapes of control characters inside markup tokens -> sampler derives control and non-printable characters.
- Lua checker: rust-anything default recording missed a nesting-limit off-by-one (caught by the agent's own unit test and the held-out set) -> held-out is mandatory.
- tokenize: correct port, 1.6x slower (JSON bridge) -> pick the unit by result size.
- mutation driver: `subprocess` could not find rust-anything (Windows parent-PATH lookup) -> full paths.
- sampler v1 scored 77% of mutants: survivors needed the code's own tokens, other-script digits and argument
  combinations -> v2 mines the original's literals and regex runs (81%), v3 adds hypothesis from_regex examples and
  argument cross-pollination (93%, no hand-built cases).
- mutation gate on the tool path: one Lua-checker mutant took minutes (release + LTO rebuild, multi-MB diff) ->
  `--fast` generated replay test.
- the archive-scanner workloads run `python -I`, which never loads the sampler hook -> sample_calls drops -I/-S/-E/-s and
  fails loudly when the hook did not run.
- page-overlap scorer (JS): both tools recorded ONE distinct input (20 identical calls); 2.7x / 1.7x only, because
  7 MB crosses napi per call; Unicode 17 vs 18 tables; lone-surrogate path -> U+FFFD in both ports (known diff). 51 min,
  5 gate rounds (first: size cap 394 > 383 lines after rustfmt).
- sampler on the language detector: every call fell in one class ('str') -> one class per enum-like result value.
- a held-out set of real scripts from one source was 99.8% English for a language detector -> a held-out source must cover
  the outcome classes (count them before trusting it).
- validator from scratch (agent given only this skill): 8.0x end to end, 98% mutants, 3045/3045 on our
  held-out, 66 min. It hit: `profile` refusing `-X utf8`; no tiebreak between engine rows; no way to mutation-test a
  fast-anything port (pure-core pattern); a looping mutant hung the gate and one test grew to 10.8 GB (gate now has
  `--timeout` and `--mem-mb`); a rerun's baseline used the LAST mutant's stale build (copy2 kept old mtimes; now
  copyfile); only 2 outcome classes for a message list (classes per message-kind set); no type flips, surrogates or
  table edges in the sampler (`--boundary`, `--surrogates`, 5% type flips); 91% passed with repr arms unreached (read
  every MISSED line); a false U+0085 trap (fixed); line-only coverage (branches added).
- language detector inside a static archive scanner (agent given only this skill, 81 min): survey
  29.77 -> 18.06 s (1.65x; 16x per call), 99% mutants, 52,312/52,312 own + 50136/50136 our held-out under 2 hash
  seeds. It hit: profile detecting C (`--lang python`); cProfile share 63% vs 44% timed (sampler prints the timed
  share); outer calls never reaching the regex helpers (`--fn unit,helpers`); a hash-seed tie in the ORIGINAL (`equiv
  --seeds`); `--fast` crashing on a fast-anything crate (clear error); MAX_PATH making every mutant unviable at a 0%
  score (short work dir, fail fast); looping mutants (timeout); `bytes` arguments not recordable (pyval markers).
- sampler on the same validator core (259 mutants), no hand-built cases: v3 91% (22 missed); v4 +classes per
  message kind, type flips, table edges 95% (13); v5 specials beside random literals 95% (13: none landed inside a
  token, 0 of 27,335 cases); v6 specials at every position of regex-branch examples 97% (8: all 5 repr arms killed);
  v7 +same literal in both strings, random near misses 98% (6); v8 near misses from the 3 shortest examples at every
  position 98% (4 missed, all 4 equivalent): every killable mutant caught, as many as the agent's hand-built held-out
  and boundary sets. Lesson: count the cases that reach a missed arm before adding more random cases; build the shape
  the arm needs.
- JS twins: `node:readline` split a JSONL line at a raw U+2028 inside a page -> equiv.mjs splits on `\n` only;
  the first sampler run tried to write ~1.7 GB (every derived case kept the whole 7 MB page map) -> distinct calls only,
  always cut arguments over 256 KB to 2-6 members, stream the output.
- production Postgres check (read-only): no Rust lever: the measured time went to backups, a polling monitor and one
  query plan; fix by an index, a precomputed table or a schedule change. A Rust rewrite of the server would not touch
  any of them.
- shipped the language detector: `fast-anything build` in a fresh worktree said "nothing ported yet" (it needs
  `.fast/state.json`, which holds the scratch paths of the port run) -> the port ships `gen/build.py`; the abi3 `.pyd`
  LOADED on Python 3.11 (Unicode 14.0) and would have answered from 15.1 tables -> UNIDATA_VERSION guard in the module
  init (3.11 now falls back, checked); the tables also embed the module's own word lists -> a repo test regenerates
  and compares (a planted stopword failed both tests). Gate 3 in the worktree 55,439/55,439; the repo's tests (150
  passed, 43 skipped) with the port on and off; live survey 30.99 -> 18.72 s, JSON and md identical.
- tools/selftest.py (new) found two real bugs on its first run: sample_calls.mjs ran the workload through an
  unquoted Windows shell, so a node path with a space ("C:\Program Files\nodejs\node.exe") never started (now direct
  spawn, quoted shell only as a fallback); and neither sampler built text whose letters are all non-ASCII or absent, so
  an ASCII-only port (`[a-z]` for `\p{L}`) passed equiv.mjs (now class-strip edits, and the specials, including U+0130
  whose lowercase is two characters, go through the JS edge loop). Also: `go` without `--agent` is safe (quirk row
  corrected from its --help).
- JS tools on CommonJS and TypeScript (selftest): TypeScript worked as is (Node 24 strips types; the sampler's
  load hook and equiv's double import both fine); CommonJS failed in equiv.mjs ("port did not load": Node caches a
  required file by name, a ?query does not reload it) -> require twice with the cache entry dropped, coverage picks the
  first-compiled script. Both now in selftest.py.
- language detector follow-up: its ties and the survey's encoding totals followed set order. Sorted both: 0 of
  55,448 inputs seed-dependent (8 seeds), still 55,448/55,448 equal to the port (which already broke ties
  alphabetically), survey outputs byte-identical across seeds, parsed results unchanged. Rule: a seed-dependent
  original gets its own fix, then the comparison needs no --seeds caveat.
- collateral damage: builds on every core can starve lower-priority background processes on the same machine -> run
  the build and the mutation gate at idle priority, at most 2 builds at once.
- Lua checker on the rewritten skill (agent given only the skill, rust-anything route, 132 min): workload
  4.85 -> 0.18 s checked time (27x; 17x process wall 4.92 -> 0.29 s), rust-anything gate 121,599/121,599, mutation 100%
  (446 mutants, after two input rounds: 82% sampled-only, 96%), equiv 131,067/131,067 with messages + 8 seeds; OUR
  held-out 1,557/1,557 (1,074 cases from 219 real scripts it never saw, 60 legacy-byte/lone-surrogate cases via its
  wrapper, 423 earlier). Its 13 errors, fixed: helpers with 4 MB arguments stalled the sampler (big calls keep 20 a class);
  `--boundary` hung 414 s in a backtracking regex (each pattern now in a child killed after 20 s; the same run finishes
  in 32 s); temp folders left behind (sampler, equiv, JS sampler now clean up); rows 1 and 5 conflict (wrapper recipe);
  dead languages/ path (GitHub link); bridge exports every function (how to keep one); the "sampler catches
  everything" claim (true on the validator, 82% on a parser: generate missing syntax classes); `--fast` silently
  overrode `--check` (now an error) and no partial rerun (`--rerun <log>`); a plant must fail both drift tests;
  RUST_ANYTHING_MODE=old for anything computing expected answers after enable; known-diffs.jsonl; undo compared against
  a pre-enable copy. selftest.py 24/24 after the fixes.
- the Lua checker port (17x, every gate green, 1,557/1,557 held-out) is NOT shipped: the host app's gate runs real Lua
  5.3 through lupa first and the Python checker only when lupa is missing, and lupa 2.8 is installed everywhere it runs.
  The test workload called check() directly, so nothing caught it. Rule added (step 2.5): find the callers and prove the
  unit runs on the production path before porting.
- markdown knowledge-base search CLI over Basic Memory (not a port; section 0 row 2): the first estimate was 6 s -> 0.2 s
  by reading SQLite directly. Basic Memory 0.24.1 runs any query without uppercase AND/OR/NOT as HYBRID (FTS + vector), so
  the honest floor is the embedding model: 2.4 s plain via Basic Memory's own SearchService in a lean child, 75 ms for
  AND/OR/NOT via stdlib FTS5; 509/509 byte-identical. Equivalence also caught Click expanding $VAR, ~ and globs in argv
  on Windows before Basic Memory parses them. Lesson: find the mode the tool actually runs (read its source) before quoting
  a floor.
- Static archive scanner, read-once (not a port; the lever the speed audit found): estimated about a third of the wall
  clock from the profile's open and read share; built, it gave 7.06 -> 6.45 s, about 9%, opens 1,968 -> 1,121, 92
  inputs byte-identical. The byte compare first needed a fixed PYTHONHASHSEED and the external syntax checker off:
  two runs of the unchanged scan already differed. Lessons: quote the re-measured gain, not the profile's share;
  make the output deterministic before comparing it.

## Kit edition
- The kit copy of tools/selftest.py passed 24/24 (Python 3.13 with coverage and hypothesis, cargo present). With
  `--no-cargo` it passes in about 3 s; hiding hypothesis fails 2 checks (no paired literal, the planted bug missed),
  hiding coverage fails 1 (coverage report), and a Python 3.11 with neither failed 3. Hence `requirements.txt`.
