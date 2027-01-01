---
name: speed-audit
description: "Use for 'make X faster', 'why is X slow', 'speed up', 'optimize', 'latency', 'it takes forever', and before shipping anything a person waits on or a build that adds work to a hot path. Splits the wall clock and fixes only the biggest share. NOT for a slow network line or a slow company VPN."
license: MIT
compatibility: Any project; uses the profilers of its language.
---

# speed-audit: measure first, then fix only the biggest share

## The loop (every step leaves a number)
1. **Problem statement.** Name the wait a person feels and the workload that produces it. Freeze one representative workload (real inputs, not the test suite). Ask: was it ever fast, and what changed?
2. **Baseline and noise.** Run the unchanged code 3+ times (an A/A run) and report median, p90 and spread. A later "win" smaller than that spread is not a win: report it in tiers, never ranked inside the noise.
3. **Split the wall clock and rank it by share.** A lever can save at most the share it touches (Amdahl), so skip anything under about 2%. Measure wall time, not just CPU:
   - Python: `python -X importtime`, `cProfile` sorted by tottime, `py-spy record --idle` (I/O waits show).
   - Process start: time `python -S -c pass` beside the real call.
   - Agent and model time: the session transcript's timestamps, or Claude Code telemetry where the company allows it.
   - Node: `--cpu-prof`.
4. **Pick the cheapest lever that reaches the top share**, in this order (stop at the first that works):
   1. Run the same code faster: a cached-bytecode launcher (Python never caches the script it is started with), and lazy imports (PEP 810 on 3.15; `-X lazy_imports=all`).
   2. Stop redoing work: cache keyed by content hash or mtime; a persistent process (an `http` or `mcp_tool` hook, a daemon) instead of a spawn per call.
   3. Fewer or parallel round trips: parallel read-only calls, batching, a hook `if` field that skips the spawn.
   4. Model side: smaller model or lower effort for the step, keep the prompt cache warm, streaming. Fast mode costs extra, so it is the user's call.
   5. Better algorithm or data structure in the same language. Try this before any port: most published "language" wins were really algorithm or threading wins.
   6. Compile the hot pure function: mypyc or Cython in place, or a Rust port with the `rust-port` skill (section below).
   7. GPU or SIMD, only for real number crunching.
5. **Prove the change behaves identically.** This gate is mandatory: agents are weak at performance work (GSO < 5% Opt@1).
   - Record real inputs: transcripts, logs, or the tool's own recorder. Replay old and new in separate processes exactly as production runs them, and compare return value, stdout, stderr, exit code and exceptions.
   - Isolate state per run (log dirs, once-per-session markers, caches).
   - Normalise only what is provably random (temp paths, timestamps), and say what you normalised.
   - Hold back some inputs the change was not tuned on. For inputs never recorded, add a Hypothesis `ghostwriter.equivalent` differential test.
   - **Test the test:** plant one small bug (off-by-one) and the gate must fail; then restore.
   - A safety control (a blocking hook) must be no easier to tamper with after the change, and must still block when its process is down (`onFailure: "block"`; an `http` hook lets the action pass by default). An unkeyed hash only rejects stale caches, not forged ones, and a gitignored cache hides a forgery that an edit of the tracked source would show.
6. **Re-measure end to end** on the same frozen workload, with the same 3+ runs and the load average noted, and compare against the A/A spread.
7. **Ship with an undo**: one line to revert, plus the replay harness kept next to the code or in the skill folder so the next change re-runs it.
8. **Budget.** For a hot path, write the number down (in a KB note or a code comment), so the next change that regresses it is caught.

## Anti-methods (refuse these)
- **Streetlight:** profiling only what is easy to see.
- **Random change:** tweaking until the problem goes away.
- **Passive benchmarking:** collecting numbers without finding the limiter.
- **Porting a function under about 2% of the run.**
- **Optimising CPU when the wait is the model or the network.**
- **Shipping without the equivalence gate.**

## Rust ports: the `rust-port` skill
Every Rust port runs through the `rust-port` skill where it is installed: it decides whether Rust is the lever (databases, search
and process start are not) and holds the gates.

## Report shape
One table: workload · baseline median/p90 (A/A spread) · after · share of the felt wait · proof (N identical / planted bug caught) · undo. Then one line on what was not measured.
