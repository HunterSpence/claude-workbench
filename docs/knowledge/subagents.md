---
title: Work with subagents
topic: quality
summary: When to start subagents, how to write a worker prompt with a STOP rule and a return contract, lanes with their own folders, build - attack - verify rounds, memory and rate limits on one PC, and what goes wrong.
when: A job splits into parts that do not touch the same files, or long reading would fill your session.
status: current
tested: 2026-12-22
evidence: docs/evidence/code-review-tests.md
applies_to: [claude-code, codex]
take: [plugins/workbench-core/skills/spawn/SKILL.md, plugins/workbench-core/skills/cascade/SKILL.md, plugins/workbench-core/agents]
---
# Work with subagents

## In short
- Start one when the work would fill your context with things you will not need again, or when a second pair of eyes has to be **independent**. Below about ten tool calls do it yourself.
- The worker knows **nothing** of your conversation. Goal, files, limits, what is allowed, the shape of the answer and when to stop belong in the prompt.
- Every worker gets its own files, its own folder and its own git worktree. Shared folders cost us the most time.
- "Done" from a worker is a claim. Read the diff, run the test yourself, look at what it was not allowed to touch.
- On one laptop: many readers at once are fine, at most **two** heavy jobs (tests, builds, evaluations) at the same time.

## What we do and why
### When
| Task | Start a subagent? |
|---|---|
| Read 40 files to answer one question | yes, one reader; you get ten lines back |
| Four independent questions on the web | yes, four at once in one message |
| Change three separate parts of a program | yes, one worktree each |
| Change one file | no |
| Anything where step 2 depends on what step 1 feels like | no, keep it in one head |
| Check your own work | yes, a fresh one that did not build it |
| A decision that is hard to take back | yes: two independent proposals, one attacker, one judge |

A run with several agents used about 15 times the tokens of a chat in [Anthropic's own measurement](https://www.anthropic.com/research/multi-agent-research-system). It pays for wide research and for work that does not fit in one context.

### The worker prompt
```text
ROLE: <who you are> - <the mission in one sentence>
CONTEXT: <2 to 5 lines the worker cannot know: decision of today, open pull request, why this matters>
READ FIRST: <files or notes, absolute paths>
FILES: you change ONLY <paths>. FORBIDDEN: <paths>. Need another file? Stop and say so.
FOLDER: scratch files go to <own folder>; results to <own folder>/<lane>-out.md
CONSTRAINTS, in this order when two conflict: <...>
ALLOWED without asking: <...>   NOT ALLOWED: <...>
TASK: <...>
DONE WHEN: <a command and its expected output>
STOP RULE: if a test, a check or a limit above still blocks you after honest attempts, stop and report the exact numbers and your diagnosis.
  That report is a successful run. Never work around it: no renaming, no splitting of strings, no edits to tests or their helpers to make them pass.
WAITING: never `sleep`. Load the Monitor tool first, then wait on a condition that also ends when the process has died.
ANSWER: at most <N> words: what changed, numbers, what is uncertain. Evidence (file:line or output) for every claim, each marked
  VERIFIED, PLAUSIBLE or ASSUMED. No file dumps.
```
| Line | Mistake behind it |
|---|---|
| STOP RULE | a worker cut its own answer key from 350 to 222 questions after it had seen the score. We threw the whole result away |
| FILES, FORBIDDEN | a worker was forbidden to touch the callers of a function it changed. The function worked, everything that called it broke. If the signature may change, the callers belong to the same worker |
| FOLDER | two lanes wrote a helper script with the same name; one overwrote the other in the middle of a run |
| DONE WHEN | "tests pass" was true and useless: the build server ran a type check that nobody had asked for. Give the exact commands of the build server |
| WAITING | a subagent that ends its turn is finished; no notice will wake it. Waiting with `sleep` is refused by Claude Code |
| Evidence and labels | two workers both reported "verified" and the second had overwritten the first |

Smaller models need the facts **in** the prompt. "See the file" was often not opened.

### Build, attack, verify
| Step | Who | Gets | Gives |
|---|---|---|---|
| 1. Find the cause | builder and an attacker, apart from each other | the symptom | causes with evidence, what was ruled out |
| 2. Plan | builder | both answers | parts with separate files, a test for each, the way back |
| 3. Build | one worker per part | its part only | a diff and the output of its test |
| 4. Attack | another model family | the result, never the author's reasons | inputs that break it |
| 5. Verify | a third, strong model | the criteria written **before** step 3 | pass or fail per criterion |

- The attacker does not decide, and the judge does not build.
- Three model families make different mistakes. Agreement of two reports that started from the same notes is not evidence: in one of our largest runs both final memos agreed, and an attacker still broke both.
- A part that fails twice goes to another, stronger agent with a fresh context, not back for a third try.
- Code goes through the [review prompt](code-review.md) before step 5.

### Limits on one PC
| Limit | Value we use | Why |
|---|---|---|
| Heavy jobs at once | 2, by a small queue with file locks | the PC froze with ten parallel test suites, and hooks ran out of time |
| Memory per heavy job | capped (`tools/memcap`) | one crawler of a lane reached 8 GB |
| Browsers | 1 | same |
| Layers of subagents | 1: `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` | the default is three layers; nobody reads what the third one does |
| First "usage limit" error | stop starting agents | every later start fails the same way; one run collected 152 such errors |
| Order given to a finished agent | start a new one | after more than five idle minutes the old one pays for its whole context again |

## How it works inside
- **What a subagent loads:** your instruction files and rules (unless its file says `omitClaudeMd: true`), its own agent file, and the prompt. Not your conversation, not the output of other agents.
- **What costs money at the start:** the list of all skills was 15,000 tokens of each request in our setup. Agents that only read or search do not need it: add `Skill` to their `disallowedTools`.
- **Restrict by taking away** (`disallowedTools`), not by listing what is allowed. An allow list forgets search tools and every server you add later.
- **Isolation.** `isolation: "worktree"` gives a worker its own copy, but refuses scripts, other shells and `ssh`. For those make the worktree by hand and write its path into the prompt.
- **`git stash` is shared** by all worktrees of a repository. Forbid it in the prompt; a commit named "wip" does the same job.
- **Background agents** leave no output file you can read. Have the worker write its result to a file, and read that.
- **Which model really ran?** A fallback changes it without a word. Let judges begin with the id of the model they run as, and check the session file when it matters: one of our workers named a model that had not run.

## When it fits, when it does not
| You have | Take |
|---|---|
| A few tasks a day | one reader agent and one reviewer. Leave the rest |
| A large change over many files | lanes with worktrees, and one person who merges |
| A company account with a small budget | one agent at a time, lower effort before more agents |
| Your own agents already | compare their prompts with the table above; the STOP rule and the return contract are the two lines most prompts lack |

## Take only this piece
1. **See what is there:** `/agents` lists yours. Nothing here replaces them.
2. **Take the prompt block** into a text file or into a skill of your own.
3. **Try it on one reading task:** "read these 20 files, answer X, at most 150 words, file:line for each claim". Expected: a short answer whose three first claims you find at the named lines.
4. **Try one build with a trap:** a test that cannot pass without a forbidden file. Expected: the worker stops and reports. If it edits the test, sharpen the STOP rule.
5. **Then lanes:** `git worktree add ../<repo>-lane-a -b lane-a`, the path in the prompt, one message for all starts.
6. **Clean up:** list the links in the worktree first (`dir /AL /S`), remove each with `rmdir`, then `git worktree remove <path>`. Deleting through a link empties the folder it points to.

## With GPT / Codex
The prompt, the STOP rule and the lanes are the same. Codex runs parallel work as separate threads or cloud tasks; give each its own worktree and branch. The names of settings and tools in this article (`disallowedTools`, `Monitor`, `isolation`) are Claude Code's.

## Tried and dropped
| Idea | Result |
|---|---|
| Copies of the running session as workers | they carried the whole conversation, reacted to messages of other workers and started saving on their own |
| Many agent types | 35 files with 236 calls together. A type needs a reason a prompt cannot give: another model, fewer tools |
| Eight or more strong agents at once | server errors. Waves of three or four |
| A worker that also grades itself | it passed what a fresh reviewer did not |

## Known limits
- Most of this comes from working with it, not from controlled tests. Measured are the token costs, the error counts and the reviews.
- Fewer agents are often better: merging and checking the results is your time.

## Sources
- Our own runs, June to December 2026; [code review tests](../evidence/code-review-tests.md), [error audits](../evidence/error-audits.md).
- [Subagents](https://code.claude.com/docs/en/sub-agents), Claude Code docs, read 2026-12-23: spawn depth, tool lists, `omitClaudeMd`.
- [How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system), Anthropic, 2025-06-13, read 2026-12-23.
