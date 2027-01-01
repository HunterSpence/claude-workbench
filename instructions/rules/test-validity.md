# Test-validity checklist (test the test before trusting a pass or a null)

Read this before any adopt or reject decision, any gate, and any benchmark claim. A null result
that fails an item is UNTESTED, not a rejection. A pass that fails an item is not evidence.
This file is read on demand; it is not imported into every session.

## Before the run
1. **Published evidence and its replication tier.** R0 author-run only, R1 one independent
   replication, R2 two or more. Vendor benchmarks count as R0.
2. **Positive control first.** Reproduce the published effect on its own benchmark and config
   before testing on your data. If the control fails, audit the harness before concluding anything.
3. **Workload match.** The test must include the workload the technique claims to help. A tool for
   multi-file agentic work tested on single-turn toy tasks with tools off proves nothing.
4. **Power.** State the minimum detectable effect from a pilot's real paired spread. Flag ceiling
   and floor effects (a baseline within a few points of the bound). A small split can only see
   large effects; say how large.
5. **Strongest baseline.** Compare against the strongest plausible version of the alternative, plus
   the published number. Never a weak baseline alone.

## During the run
6. **Prove the arm was applied.** Read component identity from the live objects, check that call
   counters are non-zero, and check that the settings dump matches the live objects. Arms get
   silently dropped by hook timeouts, plugin fallbacks and wrong defaults.
   For a live check, prove the path: require the log line of the call you meant to test (a tool call,
   then a later normal end of turn in the same session) and log the stop reason and block types of every call;
   a field printed on every reply proves nothing.
7. **Prove each test fails for its own reason.** A test for a function that does not exist yet fails on the base
   commit with an import error, which proves nothing. Prove fail-first by mutation instead: in a copy of the new code,
   break each fix in turn and confirm that a named test fails, each for the reason it was written for.
8. **No silent skips or defaults.** Fail the run on undeclared skips. Pass every case explicitly;
   a CLI default can leave a case out of the suite.
9. **Read exit codes directly.** Never through `| tail`, `| head` or `| grep`, which replace the exit
   code with their own.
10. **Test at the boundary where the bug lives.** A same-process test cannot reproduce a
   cross-process bug such as lock contention between many processes.
11. **Quiet machine for timing.** A latency run on a loaded machine is invalid: rerun it, never count it.

## After the run
12. **Calibrated statistics.** Percentile bootstraps under-cover at small or sparse n. Use a
    calibrated interval and a sign-flip or split-half null on real differences. A byte-identical
    rerun proves determinism, not power.
13. **Separate confounded arms.** Ablate: when two changes ship together, measure each alone.
14. **Check for benchmark artefacts.** Use a fresh holdout disjoint by id and by text, per-type
    splits, and a non-templated set (a gain can be template fitting).
15. **Negative flips.** Count the cases the change broke, not only the average gain.
16. **Re-measure on current code.** A documented limitation may already be fixed.

## When a model is the judge
- **A judge favours its own model.** In one of our tests on the same pairs of texts, an Opus judge went
  5 to 1 for Opus, a Sonnet judge 4 to 0 for Sonnet, and a judge from a third maker 3 to 3. Compare
  models only with a judge from a third family. A same-model A/B (prompt or pipeline change) may use
  any judge.
- **Judge every pair twice with the sides swapped;** a pair counts as won only when both passes agree.
- **Hold out whole documents.** A change that fixed the flagged errors of the document it was tuned on
  can lose on the others.
- **Agreement between judges that read the same inputs is not evidence:** they can misread it the same
  way.

## Mutation traps (breaking the code to see that a test fails)
- **Filters joined with AND** get tested only together, so removing one goes unnoticed: give each a row
  that only it excludes, plus a row that passes all of them.
- **Stale bytecode:** a same-size rewrite within the same second can run the old `.pyc`, and the mutant
  "survives". Run with `-B` or clear `__pycache__`.
- **Copied symbols:** `from x import f` and dispatch tables keep the old function after you patch the
  module: patch every holder, and prove the mutant ran.
- **A floor that hides a rule:** a negative case that also falls under a sample-size minimum fails for
  the wrong reason. Meet the minimum inside that case.
- **Untested defaults:** when every test passes an argument, flipping its default survives.
- **A list imported from the code** to parametrize a test: deleting an entry deletes its test. Write the
  expected list in the test.
- **A control that reads its own answer:** a check that takes its free parameter from the run it checks
  agrees by construction. Fix the parameter before the run.
