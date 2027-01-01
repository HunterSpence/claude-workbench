---
name: cascade
description: "Debug, fix, build, refactor, migrate or harden (it is broken, add a feature, root cause, flaky test): diagnose, plan, implement, verify and review by risk, with parallel-slice and best-of-N modes. Skip one-line fixes and pure research or decisions."
license: MIT
compatibility: Claude Code with the workbench personas and git.
---

# cascade: debug, fix and build in phases

Each persona's model and effort live in its own agent file (`agents/*.md` frontmatter). Pick the
persona, never a `model:` override. Worker prompts follow the `spawn` skill, section 4. A user who
names personas, models, counts or effort overrides this file.

## Debugging: root cause first
**No fix without a root cause you can demonstrate.** A report names a symptom; the fix goes where the cause is, usually in a
function every caller shares.
- Starting from an error line or a failing build? Search known failures first: `kb_search.py "<symptom words>" --domain _shared --limit 5`.
- Write the symptom down exactly and reproduce it. List up to three hypotheses, each with what would refute it, and run the
  cheapest discriminating check first. Change one thing per experiment.
- Add one regression test, watch it fail without the fix, then pass.
- Method, invariant checklist and report shape: [references/debugging.md](references/debugging.md). Read it for any bug that
  survives one look.

## Phases: each hands a WRITTEN artifact to the next
| # | phase | persona | output |
|---|---|---|---|
| 1 | DIAGNOSE (M/L: two lanes) | `flagship` + `red-team` briefed "diagnose, do not attack" | ranked root causes with evidence (file:line, log line, repro) and what was ruled out |
| 2 | PLAN | `flagship` | slices with disjoint owned files, an acceptance test per slice, risks, rollback |
| 2b | PRE-MORTEM (L) | `red-team` | attacks on the plan; the planner revises once |
| 3 | IMPLEMENT | S: `flagship`; 2+ disjoint slices: one `implementer` each (infra slices: `ops-runner`) | diff plus the slice's test output |
| 4 | VERIFY | code: the Review path below; anything else: `blue-verify` | pass/fail per acceptance test, plan-vs-diff gaps, defects |

## Size first (one line: "Size: S, because ...")
- **S (default)**: cause known, or at most 2 files. One `flagship` (or the main loop, when it runs that model) diagnoses, plans
  and builds; verify per phase 4.
- **M**: cause still unknown after one pass, or 2+ disjoint slices: phases 1-4, workers per *Parallel slices*.
- **L**: production, money, irreversible, or more than 5 files: M plus 2b, and the risky row of the Review path. A
  hard-to-reverse architecture call: *Best-of-N*.

## Rules
- Merge the two diagnoses yourself. If they disagree on the root cause, settle it with the cheapest
  discriminating check (a log grep, a repro, one test) before planning. If none exists,
  `blue-verify` adjudicates on the evidence.
- Escalate, don't retry the same way. A slice that fails VERIFY twice goes to `flagship` (a failed
  S run sizes up to M). A fix that verifies while the symptom persists means the diagnosis was
  wrong: back to phase 1 with the new evidence.
- Re-reviews converge: from the second round the reviewer reads only the new diff, names the bug class so the worker fixes
  every instance, and never repeats a finding. Stop after two rounds in a row with no new confirmed finding.
- VERIFY tests the test first. Every acceptance test, benchmark or gate result is checked before it
  counts: a positive control exists, the change was proven applied, the workload matched, exit codes
  were read directly, and nothing was silently skipped or defaulted.
- Filter to text files before any bulk replace: a regex over a backup or data tree rewrites binary files (databases,
  archives) it should never touch. A container restart keeps its old environment: after an env change, recreate
  the container (`compose up -d`) before you call it verified.
- The repo's own instructions hold in every phase. Anything that spends money stops for the user's confirmation.
- Report one line per phase (diagnosis, plan, slices, verify verdict, escalations), naming the
  persona behind each.

## Review path (code; sized by what the change can hurt, not by its length)
| risk | what it is | review |
|---|---|---|
| small | up to about 50 changed lines, nothing from the risky row | read the diff yourself (and your commit-time review, if you run one) |
| normal | every other pull request | one review of the whole branch, one of the two ways below |
| risky | money, personal data, sign-in, deletion, or anything sent to a third party | as normal, then `blue-verify` as the gate; a fix made after the last pass gets its own pass on the new diff |

**The reviewer runs code with your rights, your credentials and your network access.** Use it only for changes from people
you trust: your own or your team's. For a branch, pull request or repository from a stranger use `repo-review` (an isolated
session) instead, and never run its tests on this machine.

Commit first, then run the review one of two ways. Both use your own permissions.
- **A reviewing subagent** (`red-team`, or `blue-verify` for a risky change; both have a shell, so they are not read-only):
  give it the text of [references/review-code.md](references/review-code.md) with its three blanks filled (the commit range,
  what the change does and what a miss costs, the test command).
- **Claude Code's built-in `/code-review`** on the branch.

A review finds and does not judge: check each finding against the code, fix, then run the tests.

What was measured, from our tests (December 2026, 7 past changes with 15 known defects): the prompt above found 13 at about
$0.58 a review, `blue-verify` with a usual prompt 11 at about $1.21. The lead in defects is inside the noise; the lower cost
held in all 7. **That was a separate session that could run the code. The subagent form here was not re-measured**, and in one
small comparison the same text in `red-team` found 4 of 8 where the separate session found 7 (3 changes, one run each).
The built-in `/code-review` on Sonnet at high found 11 of the same 15 at about $0.44.

- Before the review, name the existing tests that cover the callers of what changed, and run them. Unrelated changes go in
  separate pull requests.
- **Stop patching, redesign:** two rounds of holes in the same check means the third fix does not add another condition. The
  review's `DESIGN:` line usually names what to remove.

## Parallel slices (2+ disjoint slices)
- One worktree per worker (`isolation: "worktree"` or `git worktree add`). Never share a working
  tree, even with disjoint files. A slice that runs scripts or remote commands gets its own
  `git worktree add` path written into its prompt.
- Before removing a worktree, list its junctions (`dir /AL` in cmd) and remove each with `rmdir`, never `rm -rf` or
  `git worktree remove --force`: a delete that walks through a junction deletes the real files it points to.
- Worker prompts forbid `git stash`: the stash stack is shared by every worktree of a repo, so two
  workers stashing at once pop each other's work. Set work aside with a WIP commit or
  `git diff > x.patch`.
- Each prompt states its OWNED and FORBIDDEN files inside the prompt itself, not only in the plan.
  A worker that needs a forbidden file stops and reports. Launch all workers in one message.
- Tag the start (`git tag pre-<mission>-<date>`) and keep the tag after the merge as the rollback point.
- Write the gate criteria BEFORE launch, blind to any output. Never add or soften one after seeing a diff.
- The orchestrator reads every diff and never merges on a worker's self-report. Edits to tests, test helpers or gates need a
  stated reason.
- `blue-verify` scores each criterion on its own. A failure goes back to that worker; it is not
  patched inline (a one-line typo excepted).

## Best-of-N (L size, hard-to-reverse architecture calls)
Write the criteria first (right problem, constraints honoured, nothing forbidden crossed, evidence
attached). Run 2-3 independent candidates (`flagship` + `green-team`; angles: smallest change, what
breaks in production, easiest to maintain), none seeing another. `red-team` refutes each candidate
from the solution alone, never from its author's justification. `blue-verify` judges against the
pre-written criteria, may graft one named idea from a runner-up, and labels each claim VERIFIED,
PLAUSIBLE or ASSUMED.
