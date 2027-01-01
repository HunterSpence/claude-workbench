---
name: rust-port
description: "Make Python or JS/TS code faster with Rust, verified: decide if Rust is the lever, measure, pick the unit and engine (rust-anything or fast-anything), sample cases, pass four gates, ship with an undo. Use for 'port to Rust', 'make X fast', 'rebuild Postgres in Rust'. NOT for model or network waits."
license: MIT
compatibility: A Rust toolchain, plus Python or Node.js for the code being ported.
when_to_use: "ALWAYS load before any Rust port or any rust-anything or fast-anything run"
---

# rust-port: make a slow function fast with Rust, and prove it answers the same

Built from head-to-head tests of both tools on four programs and three end-to-end runs by agents given only this skill
(8.0x, 1.65x and 17x, every gate passed). `LOG.md` beside this file holds the error log and the evidence; the full
record is `docs/evidence/rust-port-tests.md` in the kit repository. Paths
`tools/...` are relative to this skill's folder: pass the full path when you run one from the project.

**Never:** run `rust-anything setup` (section 1), pass `--agent` to `go`, build an unverified edit inside a live crate
(it goes live with no gate), work around a company-policy, proxy or install block (section 1a), or point a recording
at production data (recording runs the original's real code: use a copy and a test database).

## 0. Is Rust the lever? (answer before any port)
| the wait is | lever | evidence |
|---|---|---|
| CPU inside a pure function or unit, 20%+ of the run (timed, step 2) | **port it** (this skill) | a translation-string validator 8.0x, a Lua syntax checker 17x process wall (LOG.md) |
| process start or app boot per call | keep a process warm, or read the store directly | a markdown knowledge-base search CLI over Basic Memory: skipping 5.3 s of app boot gave 2.4 s, not the 0.2 s guessed, because the default mode is hybrid and loads the embedding model; AND/OR/NOT (pure FTS) gave 75 ms. Find the mode the tool actually runs before you quote a floor |
| a database query | `pg_stat_statements` -> EXPLAIN -> index, or query the precomputed table | a production Postgres database: the measured time went to backups, a polling monitor and one query plan; a Rust rewrite of the server would touch none of them |
| RAG / knowledge-graph quality | reranker, OR-matching keyword queries | Tantivy (Rust) only once the FTS call itself is the wait |
| the model or the network | caching, batching, fewer round trips | a port cannot touch it |

"Rebuild Postgres in Rust" is never the answer: pgrust is not production-ready, and Rust reaches Postgres only as
extensions (ParadeDB `pg_search`, pgrx). Read the database with a read-only role. Some Postgres MCP tools reject EXPLAIN
on queries that call your own SQL functions: use `EXPLAIN (GENERIC_PLAN)` through psql (PostgreSQL 16+). Never ANALYZE a
write; schema changes go through migrations.

## 1. Tools
- **rust-anything** (tested 5.0.2, built from reviewed source 7ab3a5b). Never run its `setup`: it writes
  `~/.claude.json` and `~/.claude/skills/rust-anything` and adds itself to Codex, Cursor, Gemini CLI and OpenCode. Those
  files belong to your organisation's managed settings and to this kit, and an MCP server added that way starts with
  every session unreviewed. `rust-anything doctor` (checks runtimes) is fine. Commands: `profile`, `analyze` (repo
  plan), `bridge` (crate + bindings for a unit), `record`, `build`, `diff`, `bench`, `fuzz`, `gate`,
  `enable`/`disable`, `rules --add`.
- **fast-anything** (tested 0.9.0, CLI built from reviewed source e3d8635; that release ported Python, JS/TS and Go,
  newer READMEs list more). The CLI is what this skill needs. Its Claude Code plugin is optional: if your organisation
  allows third-party plugins, scan it with the `skill-scan` skill first and keep its auto-update OFF (an unreviewed
  `.mcp.json` change would run at session start); before each update, read the diff and scan again. Commands: `scan --
  <cmd>`, `port [<id>]` (crate in `.fast/ports/<id>`), `verify`, `enable <id>`, `bench`, `disable`, `status`, `build`.
  Its own plugin skill is the upstream loop; THIS skill wins where they differ.
- **cargo-mutants** (tested 27.1.0) for gate 2; hypothesis and coverage.py in the Python that runs the original
  (`requirements.txt`). Git Bash on Windows needs `/c/...` forms on PATH.
- In `tools/` (usage at the top of each): `sample_calls.py`, `equiv.py`, `mutation_gate.py`, `pyval.py` (values in
  rust-anything's markers); JS/TS twins `sample_calls.mjs`, `equiv.mjs`, `jsval.mjs` (ESM, CommonJS and TypeScript; Node
  22.18+ runs `.ts` as is). `tools/selftest.py` runs every tool on a toy original with planted bugs: run it after any edit
  to a tool, and once on a new machine, before trusting them (section 1a).
- Work on a COPY (git archive into a temp folder, `git init`) until step 7. Both tools drop untracked state in the
  repo (`.fast/`, `rust/`). At most 2 builds or test jobs at once, at low priority: the mutation gate sets idle priority
  itself. For other builds: `start /low` is a cmd.exe form (Git Bash rewrites `/low` as a path); in PowerShell set
  `(Start-Process cargo -ArgumentList 'build' -PassThru).PriorityClass = 'Idle'`; from Python, psutil's
  `nice(psutil.IDLE_PRIORITY_CLASS)`. Builds on every core can starve lower-priority background processes on the same
  machine.

## 1a. Setup on a managed laptop
It needs: the Rust toolchain through rustup (on Windows `stable-msvc`, which needs Visual Studio Build Tools with the C++
tools), rust-anything, fast-anything, optionally cargo-mutants (without it gate 2 cannot pass, so nothing ships), Python
3.13 with `python -m pip install -r requirements.txt` (coverage, hypothesis), and Node 22.18+ for JS/TS units. On
Windows, every `python` in this skill means `py -3`.
1. Tested versions: rust-anything 5.0.2, fast-anything 0.9.0, cargo-mutants 27.1.0; newer releases are untested. Install
   each the way its upstream README says, pinned: rustup from rustup.rs;
   `cargo install --git https://github.com/erkamyaman/rust-anything --rev 7ab3a5b --locked` (5.0.2);
   `cargo install --git https://github.com/EL4CTEO/fast-anything --rev e3d8635 --locked` (0.9.0);
   `cargo install cargo-mutants --version 27.1.0 --locked`. If cargo refuses a short commit id, give the full one from
   the repository. Do NOT run `rust-anything setup`.
2. Check: `rust-anything doctor`, `fast-anything doctor`, then `python -X utf8 tools/selftest.py --no-cargo` (no Rust
   needed: the Python and Node parts; about 3 s here, allow up to a minute; ends `PASS: every check passed`). A failing
   check names the missing package: "equiv reports coverage" = coverage; "same literal in both strings" and "equiv
   finds the planted bug" = hypothesis (without it the sampler builds a weaker case set). Then the full
   `python -X utf8 tools/selftest.py` (adds the mutation gate on a toy crate; 37 s here).
3. **Any block from company policy, a proxy or an installer** (a download refused, a certificate error, an installer
   that needs admin rights, application control such as Smart App Control, WDAC or AppLocker refusing a locally built
   `.pyd` or `.dll`): stop and report it, or ask IT. Never work around it: no disabled TLS checks, no other proxy or
   network, no portable copies, no turning a security feature off.

## 2. Measure, then pick the unit
1. Baseline: the real workload 3+ times, median and spread.
2. Share: `python -X utf8 tools/sample_calls.py --module <file.py> --fn <name> --k 50 --out s.jsonl -- <workload>`
   prints "time inside <fn>: X s of Y s" (timed, not profiled). Profilers rank candidates but inflate small frequent
   functions (a language detector: 63% under cProfile, 44% timed). `rust-anything profile . -- python run.py` needs
   `PYTHONUTF8=1` instead of `-X utf8` (cProfile refuses it) and `--lang python` when the repo bundles C sources;
   `fast-anything scan -- <cmd>` likewise. Port only a share of 20%+.
3. **Pick the outermost unit whose arguments and result are SMALL** (a string in, a short list out): every value crosses
   the bridge. A Lua syntax checker's `check` ran 43.7x faster; its inner `tokenize` (900k tuples out) ran 1.6x SLOWER
   through rust-anything's JSON bridge.
4. Expect Amdahl: the language detector was 16x per call and 1.65x end to end (file reading stayed). Say both numbers up
   front.
5. **Prove the unit is on the PRODUCTION path**, not only in your workload: find every caller (`git grep`, a code graph
   if you have one) and check the condition it runs under. The Lua checker port was 17x and fully gated, yet its host
   app calls it only as a fallback when `lupa` (real Lua 5.3, C) is missing, and lupa was installed: the port would
   speed up nothing. The workload must be the real entry point (the scan, the survey), never a script that calls the unit.

## 3. Pick the engine
| situation | engine | why (test) |
|---|---|---|
| unit has classes/methods, `sys.*` calls, nested helpers | rust-anything | fast-anything refuses methods and counts `sys.setrecursionlimit` as I/O |
| Ruby, Java, C, PHP, C#, Kotlin, PowerShell | rust-anything | fast-anything 0.9.0: Python, JS/TS, Go only (check `fast-anything doctor` on a newer release) |
| small function called very often | fast-anything | 0.68 vs 0.99 us/call on one core: rust-anything converts every argument through serde JSON |
| result is a big structure | fast-anything, or move the unit outward | the JSON bridge cost more than the function (tokenize) |
| str args may hold lone surrogates (surrogateescape-decoded text) | fast-anything with a code-point read | rust-anything's bridge raises ValueError |
| want the strict gate (clippy -D warnings, no unsafe, size and literal checks, audit log) | rust-anything | fast-anything verify has none |
| JS/TS with big arguments | fast-anything | a page-overlap scorer 115 -> 42 ms vs 68 ms |
| input bytes far exceed the work per call | neither as is | keep the data in Rust across calls (`--batch`, an index object) or port the loader too |

Rows 1, 2 and 5 are constraints and win; then the speed row of the measured shape. Rows 1 and 5 together (a class-based
unit reading surrogateescape text, the Lua checker): rust-anything plus the wrapper in step 5, which hands lone-surrogate
and non-str arguments to the original (462/462 surrogate and 35/35 type cases identical). With fast-anything, add the
strict gate yourself: `cargo clippy -- -D warnings`, `#![forbid(unsafe_code)]`. **Write the logic once as a pure core
crate** (plain `&str`/`&[u32]` in, plain types out) and wrap it per engine: it is what the mutation gate tests, and the
same core in both engines is a free second checker.

## 4. Build the case set (the weak part of BOTH tools)
Their own recordings caught 32% (rust-anything keeps the FIRST 1000 distinct calls) and 66% of planted bugs. The sampler
alone caught every killable one on the validator (253/253) but 82% on the Lua checker: real scripts never contain some
syntax classes (escapes, `[==[` long-bracket levels, number forms, labels). For a parser or tokenizer, read the MISSED
lines and write a generator per class they name (Lua checker: 100% after). Every port:
1. **Sample:** `python -X utf8 tools/sample_calls.py --module <file.py> --fn <unit>,<helper>... --k 1000 --derive 2
   --boundary 3000 --out sampled.jsonl -- <workload>`. It keeps a uniform reservoir per outcome class across the WHOLE
   run (per result value, or per set of message kinds), then derives: edited strings, other-type arguments, argument
   swaps, the edges of every Unicode table the original consults, each special character at every position inside an
   example of each regex branch the code compiles (kept where it still matches, and near misses the original rejects,
   like `%$X`), and the same literal in every string argument. Name the helpers the port mirrors in `--fn`: outer calls
   never reached the language detector's regex helpers. `--surrogates` adds lone surrogates (fast-anything ports only).
   JS: `node tools/sample_calls.mjs --module <file.mjs> --fn <name> --derive 400 --boundary 300 --out s.jsonl -- node
   <workload>`; it cuts big Map/Set/array/object arguments to 2-6 members (one repeated real call becomes hundreds).
2. **Held-out:** a file from a different real source plus the domain's edge cases, built by the orchestrator and kept
   from the porting agent until its port passes. Count its outcome classes first (87 real inputs from one source gave all-English strings
   for a language detector); pick sources by something that varies. Solo: write it before any Rust and call it partly
   independent.
3. rust-anything: `record <crate> --inputs sampled.jsonl` (one file: `record` replaces the cases; `cat` several into one).
   fast-anything keeps its own recording; our files feed the pure core's replay test and `equiv`. Once a port is
   switched on, anything that imports the module to compute expected answers (`record`, your generators) runs with
   `RUST_ANYTHING_MODE=old` / `FAST_ANYTHING_DISABLE=1`, or it records the port's own answers.
4. A helper named in `--fn` that receives the whole input (a 4 MB script per token) keeps only 20 calls a class over
   256 KB; a regex that backtracks for 20 s is skipped by `--boundary` with a note.

## 5. Port
- Spawn an `implementer` (the `spawn` skill): original file + line ranges, the stub signature, this section's traps, the
  loop commands, "one cargo build at a time", and a return contract with the gate output verbatim. Hand it the sampled
  file, never the held-out.
- Python traps: `\s`/`isspace` include U+001C-U+001F (Rust `is_whitespace` does not; both include U+0085); `[^\W\d_]` is
  not `is_alphabetic`; `repr()` quote choice and `\x/\u/\U` widths; `Counter` subtraction keeps positives in first-seen
  order; str offsets are code points; `//` and `%` floor; `round` is half-even; `\d` is every Unicode Nd digit; **set and
  dict order of str follows PYTHONHASHSEED**, so ties can differ per run (a language detector: 9 of ~21k inputs). PyO3:
  `to_string_lossy` gives 3 U+FFFD per lone surrogate under abi3 (read `encode("utf-8", "surrogatepass")` bytes); its
  argument-count TypeError text differs from Python's.
- JS traps: sort is UTF-16 code unit order and stable; `toLowerCase` is full Unicode; `String.fromCodePoint` throws
  RangeError; a JS Map arrives in fast-anything as `{}` unless typed `Unknown` and spread in a shim.
- **Unicode versions differ between runtimes** (as tested: Python 3.13 = 15.1, Node 24 = 17.0, Rust std 18.0, the regex
  crate 16): generate every table (`\p{L}`, `isalpha`, `isprintable`, digits, case maps) from the ORIGINAL runtime,
  and record its version for step 7. The `regex` crate has no lookaround: hand-code it or use fancy-regex.
- Also rust-anything's per-language notes: https://github.com/erkamyaman/rust-anything/tree/7ab3a5b/plugin/skills/rust-anything/languages
- rust-anything `bridge` exports every top-level function. To port only the outer unit, delete the others from
  `port.rs`, run `refresh`, then delete their entries from `rust-anything.json` by hand (`refresh` leaves them, `record`
  makes cases for them and `gate` fails on "api").
- **Wrapper recipe** (rust-anything, Python): after the LAST `refresh` (it rewrites the file; `build` and `gate` do not),
  edit `python/<crate>/__init__.py` so the exported function sends what the bridge cannot carry (a str with a lone
  surrogate, a non-str argument) to the ORIGINAL, loaded from `rust-anything.json` root and unit with the enable block
  stripped. That keeps both the results and Python's own error text (PyO3 says "arguments" where Python says "argument").
- A difference you accept (the original's RecursionError when the CALLER is already ~1900 frames deep) goes into the
  crate's `known-diffs.jsonl` with its reason, never silently.
- rust-anything `gate` caps the port at 3x the original's lines + 50, tests included, after `cargo fmt`: write compact.

## 6. Four gates (all must pass)
1. **Tool gate:** `rust-anything gate <crate>` (and `diff` N/N) / `fast-anything verify <id>`, then
   `fast-anything status` (verify once switched an enabled port off).
2. **Mutation gate** (scores the CASES, not the port): rust-anything crate: `python tools/mutation_gate.py --crate
   <crate> --file src/port.rs --fast` (a generated replay test, ~1.4 s per mutant). Pure core crate (fast-anything): give
   it `tests/replay.rs` over a cases file computed by the ORIGINAL and run `--crate core --file src/core.rs --check "cargo
   test -q --test replay"`. Need >= 90% AND a reason for every MISSED line: an input that reaches it, or a one-line
   argument that it is equivalent (cannot change behaviour). A 91% pass once hid five unreached repr() arms; when a
   line stays missed, count the cases that reach it before adding more random ones, then build the shape it needs.
   The gate times out hung mutants (caught), caps each process at 3 GB, works in a short `%TEMP%\rpmg-*` folder (deep
   paths hit MAX_PATH), and stops after 8 unviable in a row. `--sample 120` for hundreds of mutants; after adding
   inputs, `--rerun <previous log>` tests only the mutants it MISSED (a full run was 31-37 min on the Lua checker).
   `--fast` replaces `--check` (passing both is an error), and it compares exception TYPES only: mutants that change
   only an error message are gate 3's job (`equiv --messages`).
3. **Independent equivalence + coverage** after switching on: `python -X utf8 tools/equiv.py --module <file.py> --fn
   <name> --inputs held-out.jsonl --inputs sampled.jsonl --messages --coverage --seeds 8`. It fails if the port did not
   load (both tools fall back silently), compares results and exception text, accepts any of the original's answers
   where the original itself varies with the hash seed, and lists the original's lines and branch directions no input
   reached: each gets an input or a one-line reason. A seed-dependent original is a bug of its own: fix it in its own
   PR (iterate `sorted(...)`), so both sides answer one way (the language detector: 0 of 55,448 seed-dependent after
   it). JS: `node tools/equiv.mjs ... --messages --coverage` (V8 blocks). Optional for rust-anything crates:
   `rust-anything fuzz <crate> --time 60`.
4. **Bench:** the tool's bench plus the real workload end to end, 3 runs, against the baseline spread. Output that
   varies with PYTHONHASHSEED compares as parsed JSON, or both sides run under one fixed seed.

## 7. Ship to the live repo
1. `git worktree add <repo>-wt/<name> -b <branch> origin/<default>` (never switch a shared checkout). Copy the crate:
   fast-anything `.fast/ports/<id>/` (source only), rust-anything `rust/<crate>/` minus `target/`. Gitignore
   `.fast/target`, `.fast/lib`, `*.tsv`, `state.json`, logs and recordings. `fast-anything build` only works where
   `fast-anything port` ran (it needs `.fast/state.json`, which holds scratch paths), so ship a `gen/build.py` that runs
   `cargo build --release` and copies the library into `.fast/lib`. A clone runs the original until it builds: safe by
   design, the enable block falls back.
2. **Drift checks** (a generated table holds the runtime's Unicode data AND often the module's own constants):
   - the generator writes `UNIDATA_VERSION`; the module init compares it with `unicodedata.unidata_version` (Node:
     `process.versions.unicode`) and raises ImportError, so the enable block falls back. Needed: an abi3 `.pyd` loads on
     every Python from 3.10, and Python 3.11 (Unicode 14.0) would otherwise answer from 15.1 tables (checked).
   - a repo test regenerates the tables from the live original and asserts they equal the committed file, then
     compares port and original on generated cases (the module's word lists, markup, code-point ranges; never
     third-party data in the repo). Plant one edit to the original and BOTH tests must fail; if only the constants test
     fails, the generated cases never reach that code (Lua checker: an operator-priority plant exposed a generator that
     built only syntax errors). On the shipped language-detector port both failed on one added stopword.
3. Build, `enable` (or paste the tool's exact enable block so its `disable` still works), re-run gate 3 in the
   worktree on the held-out and sampled files, and the repo's own tests with the port on and with it off (results must
   match). Commit with the gate numbers in the message, open a PR and merge it the way the repo requires, update the
   checkout the tools run from, build there, and time the real workload once each way. CI sets
   `RUST_ANYTHING_MODE=new` so a missing module raises.
4. Undo: `fast-anything disable <id>` / `rust-anything disable <crate>` (byte-exact), or revert the commit. Test it
   against a copy saved before `enable`, not `git show` (autocrlf makes the committed blob differ byte for byte).
5. Changing the original after shipping: both keep serving the old Rust. fast-anything `status` flags it,
   rust-anything flags it in `diff`/`gate` ("Stale recording"). Re-sample, re-gate. A REBUILT rust-anything port goes
   live with no gate: never `build` an unverified edit in a live crate.

## 8. Known tool quirks
| tool | quirk | do this |
|---|---|---|
| rust-anything | keeps the first 1000 distinct calls (src/from_tests.rs PER_FUNCTION) | step 4 sampler |
| rust-anything | its own `enable` edit makes `diff`/`gate` call the recording stale | `record` again after enable |
| rust-anything | generated cases for an unhinted str parameter are non-string junk | real + derived inputs |
| rust-anything | `go --agent claude` hands the port to a headless `claude -p --permission-mode acceptEdits`; without `--agent` it profiles, bridges, records, writes TASK.md and stops | never pass `--agent`; write `src/port.rs` yourself or with an `implementer`, then run `go` again or build/diff/gate |
| rust-anything | a plain JS object `{"$map": [...]}` is read as a Map | never feed marker-shaped data |
| fast-anything | refuses methods and `sys.*` "I/O" | rust-anything, or move the unit |
| fast-anything | enable block loads `.fast/lib`; a clone without a build runs Python | step 7.1 |
| fast-anything | recordings take ~400 MB per 30 big calls; mismatch diffs are truncated; one rerun recorded 1 call | check disk and the recorded count; dump a mismatch with `equiv` |
| both | silent fallback to the original on ImportError | `equiv` asserts the port loaded |
| Windows | `subprocess` finds programs on the PARENT PATH, not the env you pass | full paths (the gate adds `~/.cargo/bin` itself) |
| node | `node:readline` breaks lines at U+2028, which JSON keeps raw | `equiv.mjs` splits on `\n` only |

These were reported upstream (rust-anything issues 1071-1074, fast-anything 176-178); re-check the table on a newer release.

## 9. Learn and report
- Every run appends to `LOG.md`: unit, what went wrong, the fix, then fixes this file or the tool in the same session,
  and re-runs `tools/selftest.py` after a tool edit. A port agent's ERROR LOG section is folded in by the orchestrator.
- Report one table per unit: baseline (median, spread) · after · share of the wait · engine · cases (sampled / derived /
  held-out) · mutation score and missed-line reasons · equivalence N/N · undo. Label each figure VERIFIED (measured in
  this run), PLAUSIBLE or ASSUMED. Then one line on what was not tested.
