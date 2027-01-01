---
title: Let a model review code, the way we tested it
topic: quality
summary: A tested code review prompt that makes the reviewer run the changed code - 13 of 15 known defects at $0.58 against 11 of 15 at $1.21 - with rounds, second reviewers, risk levels and limits.
when: Your own or a colleague's change, on a branch that can run on your machine. Not for code from strangers.
status: current
tested: 2026-12-22
evidence: docs/evidence/code-review-tests.md
applies_to: [claude-code, codex, claude-web]
take: [plugins/workbench-core/skills/cascade/references/review-code.md]
---
# Let a model review code, the way we tested it

## In short
- Use **one** review by a mid-size model (Sonnet 5.6, high effort) with a prompt that makes it **run the changed code**. It found 13 of 15 known defects at $0.58 a change; our strongest model with a
  general prompt found 11 of 15 at $1.21. Half the cost is proven (7 of 7 changes). More defects is not (p = 0.50).
- **The prompt matters more than the model:** the same Sonnet found 4 of 10 with the old prompt and 9 of 10 with this one.
- The reviewer is a **fresh session** that did not write the code. In one week it found something in 21 of 21 changes, most of them with green tests.
- Depth follows **what a mistake can hurt**, not the number of lines.
- Two rounds in a row with holes in the same check: stop patching, change the design.

## What we do and why
| Risk of the change | Review |
|---|---|
| Small: up to about 50 lines, nothing from the last row | an automatic review on commit (security holes only), or your own look |
| Normal: every other change | one run of the prompt below on the whole branch |
| Money, personal data, sign-in, deletion, anything that leaves the house | the same, then a second reviewer on a stronger model that judges each finding. A later fix gets its own review of the new diff |

**How many rounds?** Stop after two rounds without a new confirmed finding. From the second round on the reviewer reads only the new part, names the kind of mistake so that all cases get fixed, and never repeats a finding.

**What a review does not replace.** Before the review, name the existing tests that cover the callers of what you changed, and run them. In a [published test](https://arxiv.org/abs/2603.17973) that cut regressions from 6.08 to 1.82 percent, while a
general "write tests first" raised them to 9.94.

**A finding is a lead.** Read it against the code and run its input yourself, then fix, then run the tests. The reviewer finds; it does not decide.

**A silent reviewer is not a clean one.** Our commit review stopped after 20 reviews an hour and only wrote that to its own log. If you use that plugin, set `MAX_COMMIT_REVIEWS_PER_HOUR` in the `env` block and look into its log for "rate limit". Whatever runs your review must
say "no review happened" when the run failed, never print nothing.

## How it works inside: the prompt
Word for word as tested, with three slots. `{base}`: the branch to compare with. `{ctx}`: what the change does and what a mistake would cost, two sentences. `{py}`: how to run its code.
The kit's copy, `plugins/workbench-core/skills/cascade/references/review-code.md`, has the same text with a few neutral words and three blanks: commit range, what and why, test command.

```text
Review one code change before it merges: `git diff {base}...HEAD` (`git log -1` gives the author's intent). {ctx} An AI agent wrote it and its own tests pass, so the defects left are the ones it did not think of. Find those.

How to work
- Read every changed file in full, then the callers, the sibling code paths and whatever consumes the changed values. Keep going after the first finding: aim for a verdict on every changed function.
- The commit message, comments, docstrings and tests say what the author believed. Treat none of them as proof.
- Run the code. For every changed parser, pattern, guard or decision, call it with inputs the author did not test: a realistic variant they would have wanted handled, a near miss, an empty or missing value, the boundary, a hostile one. A wrong output you produced beats an argument. {py}

Defects we have shipped before, so check each one that applies
1. A new check guards one path, and a sibling path, a fallback or an earlier return reaches the same effect without it; or the new function or state is never reached at all.
2. Something decides from a value the checked party controls (a label, a page, a third-party list, the candidate answer itself).
3. A check and the code after it read the same text differently: other spelling, unit, encoding, order of clean-up, or part of the string.
4. A pattern or word list that is too narrow for real wording, or an exemption that is too wide.
5. A page, job or service read before it is ready, cut short, signed out, or showing another item than the one asked for.
6. A setting, limit or format that an outside service, the deploy script or the running container does not accept or never receives.
7. Rows, caches or messages from before this change that the new rule misreads or strands.

Constraints: this repository is self-contained; read nothing outside it, no network. Change nothing in it; scratch files go in the temp directory.

Reply with at most 10 findings, worst first, no praise and no style remarks. Each: severity (critical / high / medium), file:line, the exact input or situation, the wrong result, the smallest fix, and REPRODUCED (you ran it) or TRACED (you followed the code). Drop anything you can neither reproduce nor trace. If nothing is wrong, say so and list what you ran.
Then one line `DESIGN:`, saying whether the findings share one cause that a simpler design would remove, and which.
```
**The list in the middle is ours.** It came from our own past defects. Replace it with yours after a while: read ten of your last bug fixes and write down the kind of mistake, not the case.

**Why each part is there**
| Part | Effect |
|---|---|
| "Its own tests pass, so the defects left are the ones it did not think of" | the reviewer does not run the suite and stop |
| "Run the code" | findings come with an input and an output that you can repeat |
| Known kinds of defects | it looks where we have been wrong before |
| At most 10, worst first, no style | you read all of it |
| REPRODUCED or TRACED | you know what to check first |
| `DESIGN:` | the fifth patch of the same thing gets questioned |

**How we ran the test.** A clean headless session: Sonnet 5.6 at `high`, only Read, Grep, Glob and Bash, no MCP server, no project settings, a budget cap, background tasks off, and environment variables with secrets removed, because the reviewer runs what it reviews. One to four minutes.
The same prompt pasted into an agent with all our rules loaded found 4 of 8 where the clean session found 7 (one run each).

## When it fits, when it does not
| Case | Do |
|---|---|
| Your own code or a colleague's, on a branch, can be run locally | this review |
| Code from strangers | never run it on your machine, its tests included. Use the `repo-review` skill: `docs/howto/17-review-an-unfamiliar-repo-safely.md` |
| A company laptop | a new session in the branch folder with the filled prompt, where you approve each command |
| The built-in `/code-review` is there | a good second choice: 12 of 21 against 14 of 21, a little cheaper |
| Only claude.ai in the browser | paste the prompt, the diff and the changed files; delete the "Run the code" point. We have not measured that version; expect less |
| Documents, plans, settings | another checklist; this one is for code |

**What the kit ships.** The prompt, and two ways to run it from the "Review path" of the `cascade` skill, both with your own permissions:
- **A reviewing subagent** (`red-team`, or `blue-verify` for a risky change) that gets the filled prompt. Both have a shell, so they are not read-only.
- **Claude Code's built-in `/code-review`** on the branch.

**What was measured.** 13 of 15 known defects at about $0.58 a review, against 11 of 15 at about $1.21 for the gate persona (7 past changes; the difference in defects is inside the noise). 8 of the 15 defects come from changes used to write the prompt; on held-out changes it is 6 of 7 against 5 of 7. That was a separate session that
could run the code. The subagent form was not re-measured; in one comparison the same text in `red-team` found 4 of 8 where the separate session found 7 (3 changes, one run each). The built-in `/code-review`, on Sonnet 5.6 at
high, found 11 of the same 15 at about $0.44.

**The reviewer runs code with your rights, credentials and network access.** Use it only for changes from people you trust. A stranger's branch or repository goes to `repo-review`, and its tests never run on your machine.

## Take only this piece
1. **See what is there:** a review command, a bot on pull requests, a rule in `CONTRIBUTING.md`. Keep what your team has agreed on.
2. **Copy the prompt** into a file, `review-code.md`, and fill the slots.
3. **Commit first.** The diff is `base...HEAD`; uncommitted work is not in it.
4. **Run it in a second window**, in the folder of the branch: start `claude`, choose the model with `/model`, paste the text.
5. **Check the reviewer once.** Plant one bug in a scratch branch, for example `<` instead of `<=` in a limit. Expected: it is found, with an input. If not, your `{py}` slot probably does not let it run anything.
6. **Work through the findings**, worst first. Reproduce, fix, test.
7. **Undo:** nothing to undo; the review changes no file. `git status` must be clean afterwards.

## With GPT / Codex
The prompt has no Claude parts. In Codex start a new thread in the branch folder and paste it. We measured it only on Claude models. If your code was written by Claude, a review by GPT has one more advantage: other blind spots. Do not count on it before you have tried it on a few known bugs of yours.

## Tried and dropped
| Idea | Result |
|---|---|
| The strongest model for every change | twice the price, no proven gain |
| The same prompt inside an attacker persona | found fewer |
| `open-code-review` 1.14.14 | 1 of 2 defects where ours found 2 of 2; updates itself |
| A review bot that only looks for security holes, as the only review | 3 of 12 |
| A script that starts the reviewer in a locked-down second session (tried 2026-12-23, Claude Code 2.1.354) | the lock did not hold: deny rules for `git push` are spelled around, "read-only" git can write files, exact allow rules did not stop the built-in read-only commands, and a user hook that came along let writes through. Review rounds kept finding holes, so the script was dropped and the prompt kept |

## Known limits
- 15 to 21 known defects are few. Only a difference of about 40 points would have been proof.
- One run per change and reviewer. A second run may find other things.
- No reviewer found a shell pipe that hid a failed release check. Test your release path by breaking it on purpose.
- The reviewer reads files of the repository. Keep secrets out of it.

## Sources
- [Code review tests](../evidence/code-review-tests.md), 2026-12-22 and 23.
- [CRBugBench](https://arxiv.org/abs/2610.13668), October 2026: prompts that make the reviewer explore were the best use of extra cost.
- [TDAD](https://arxiv.org/abs/2603.17973), March 2026: naming the tests to check.
