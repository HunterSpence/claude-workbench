---
title: Turn repeated errors into fixes that hold
topic: quality
summary: A learning loop for Claude Code errors - capture each failed call, classify by cause, put the fix in a hook, a rule or a note, log it, and measure what comes back - with counts from nine audits.
when: The same errors come back and you work with the agent most days.
status: current
tested: 2026-12-22
evidence: docs/evidence/error-audits.md
applies_to: [claude-code, codex]
take: [tools/error-mine, kb-template/_shared/bug-cards.md, kb-template/_shared/bug-detectors.json]
---
# Turn repeated errors into fixes that hold

## In short
- Mine the session files once a month (every two weeks where transcripts are kept 14 days, as in the kit's corporate profile), group the errors by cause, and fix only the causes that repeat. More than half of all red lines are normal work.
- **Put the fix into code when you can.** Mistakes that we fixed with a sentence came back 32 times in 12 days. Fixes in a hook, a default or a script mostly held.
- Show the lesson **at the moment of the error**, not in a file that is loaded in every session.
- Keep a log with one row per cause: status, commit, test. A cause that comes back opens its row again.
- Never store error texts in a shared place. Counts and class names are enough.

## What we do and why
| Step | What happens | Tool in this kit |
|---|---|---|
| 1. Capture | a `PostToolUseFailure` hook writes one line per failed call: time, session, tool, class | `plugins/workbench-core/scripts/bug_hint.py` writes `issues.jsonl` |
| 2. Classify | ordered rules; the first match names the class | `tools/error-mine` groups them |
| 3. Sort | noise, outside, guard at work, slip of the model, **repeated with one cause** | the table below |
| 4. Place | the ladder below | - |
| 5. Prove | a test that fails without the fix | your test folder |
| 6. Log | status, date, commit, test | a Markdown table is enough |
| 7. Measure | count the class again after two weeks | step 2 again |

### The ladder: where a fix belongs
Take the first step that fits.

| Step | When | Cost | Example |
|---|---|---|---|
| **1. Code** | the mistake can be seen in the command **before** it runs, or a default can be changed | a test; nothing in the context | a hook rewrites `cmd /c` to `cmd //c` in Git Bash; a script accepts `--out x.html` as a file |
| **2. Text at the error** | only the error message shows it | a few lines, once per session, only when needed | the bug card named by the failure hook |
| **3. A rule in the instruction file** | it is about judgment and no command or message shows it | read on every call of every session | "never retry a policy refusal by another route" |
| **4. A note** | it is knowledge about one topic | nothing until someone searches | how a database behaves when read while in use |

Three habits keep the ladder honest:
- **A rule that failed moves up.** Three returns in 30 days after a rule was written: build the hook.
- **A hook that failed has a bug.** One return is enough to look.
- **A rule nobody needed moves down.** No violation in 90 days: into a note. Safety rules stay.

### What the counts say
Window of 62 days, 6,222 errors, 99 classes: 56 percent one-off noise, 15 percent repeated and held after a fix, 8 percent sites and network, 6 percent slips of the model, 6 percent guards doing their job, 4 percent
came back after a fix. Rate: 13.5 failed calls per 1,000, 4.7 without the noise. Full table: [error audits](../evidence/error-audits.md).

### Mistakes you may have, too
| Mistake | What we did |
|---|---|
| Hooks run out of time on a busy PC, and their text or check is lost | hooks start the program directly, 30 s limit |
| An instruction taught a wrong command shape | the sentence was reworded; look at your own rules when many agents make the same mistake |
| Subagents wait with `sleep` and are refused | the worker prompt says how to wait: load the Monitor tool first, then wait on a condition. It reduced the error and did not end it |
| Python without a script fills the disk | bug card 98, and `PYTHON_BASIC_REPL=1` |
| Searches start at the home folder | a hook refuses that path |

## How it works inside
**The capture row** holds no text of the error: `{"ts","session","agent","tool","class","target"}`. The target is a tool, a server, a skill or the base name of a script of your own. The hook reads the error to classify it and then forgets it.

**The lesson at the error.** The same hook looks up the class. If there is a card, it prints one JSON object:
```json
{"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": "Known failure, card 104: import file:///C:/x.mjs, not C:/x.mjs"}}
```
Rules for that text: at most 1,000 characters, once per class and session, never the error itself, and the hook always exits 0. It has to run before the next step of the model, so it is not `async`.

**What the hook cannot see.** Claude Code refuses some calls before any hook runs: a call with wrong parameters, a tool that is not loaded yet, a foreground `sleep`. In 30 days 0 of 23 such calls reached a hook. Only a rule or a better worker
prompt helps there. A call that your own `PreToolUse` hook refuses fires no failure hook either.

**The log row:** id, class, target, count in 7 and 90 days, status (`open`, `fixed`, `by-design`, `outside`, `noise`, `waits for a person`), reason or commit, test. The script refuses "fixed" without a commit or a reason.

**The classifier** is a list of `(class, tool pattern, message pattern, input pattern)`. Two rules: the narrow classes come first, and each class has one real example in a test file, so a new rule cannot steal errors from an old class unseen.

## When it fits, when it does not
| You have | Do |
|---|---|
| Daily sessions over weeks | the whole loop, one audit a month (every two weeks under a 14-day retention) |
| A few sessions a week | the cards and the failure hook; write a card when something bites twice |
| A company laptop where hooks are managed by IT | mine and write cards; put fixes into your scripts and prompts |
| A team | cards in the repository; never raw error files |

## Take only this piece
1. **See what is there:** `/hooks` (is a `PostToolUseFailure` hook on?), and whether you already have a list of known errors.
2. **Mine once:** `py -3 tools/error-mine/error_mine.py --since 2026-12-01`. Expected: a table of the 15 biggest groups. The output is private: keep it out of repositories and synced folders.
3. **Cross out the noise.** Mark groups that are normal work, a site, or a guard. Keep those with three or more hits in two or more sessions.
4. **Place each one** with the ladder. Start with one.
5. **Write the test first**, watch it fail, fix, watch it pass.
6. **Copy the cards you need** from `kb-template/_shared/bug-cards.md`. If you copy all, take `bug-detectors.json` with it; the two belong together. Check: `py -3 -m pytest -q tools/test_docs.py -k Cards` in the kit says `passed`.
7. **Count again** after two weeks with `--since <date of the fix>`.
8. **Undo:** cards are plain text; take them out. A hook: restore the settings file you backed up.

## With GPT / Codex
The ladder, the log and the cards are the same. The miner reads Claude Code's session files; Codex keeps its own under `~/.codex/sessions`, in another format, so a miner for it would need its own reader. We have not built one.

## Tried and dropped
| Idea | Result |
|---|---|
| Teaching every fix as a rule | rules grow, are read on every call, and leak |
| Letting the model write its own rules after an error | it makes a law of one incident. A second model checks the wording for that before a rule goes in |
| Fixing on a schedule | a person starts the fix run; the nightly job only counts |
| Exemptions in a guard for each false block | several opened a hole ([hooks and guards](hooks-and-guards.md)) |

## Known limits
- Session files are deleted after 30 days by default (`cleanupPeriodDays`; the kit's corporate profile sets 14). Mine before that.
- Counts come from one heavy user. One stubborn session can fill a class: count sessions, too.
- Twelve days from incident to fix was the middle value in November. The daily count made it visible, not shorter by itself.

## Sources
- [Error audits](../evidence/error-audits.md), nine audits from 2026-09-29 to 2026-12-22.
- [Hooks reference](https://code.claude.com/docs/en/hooks), read 2026-12-23.
