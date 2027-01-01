---
title: Build a hook that guards something
topic: quality
summary: Design lessons for Claude Code hooks that block or rewrite commands - add rules beside old ones, replay recorded commands, count lost refusals, set time limits, fail open or closed, avoid false blocks, review twice.
when: A rule without exceptions keeps being broken, and an instruction was not enough.
status: current
tested: 2026-12-22
evidence: docs/evidence/hook-and-guard-tests.md
applies_to: [claude-code]
take: [plugins/workbench-core/hooks, docs/howto/14-write-a-skill-or-hook.md]
---
# Build a hook that guards something

This page gives design lessons only. It lists no pattern and no way round one. On a company laptop the company's own rules come first: a guard of yours sits on top of them and never replaces or weakens them.

## In short
- A hook is the right place for a rule **without exceptions**. For judgment use an instruction. For everything that must hold against a determined person use permissions on the server or managed settings.
- **Never replace an old rule with a better one.** Put the new one beside it: refuse when either says so.
- Prove a change by **replay**: old and new hook on every recorded command and on every test row in many shapes. Lost refusals must be zero. Ours: 0 on 96,543.
- A hook that times out or crashes lets the action **through**, unless you set `"onFailure": "block"`.
- Green tests are not enough. A second reviewer found holes in five of five versions of our guard. Two rounds of holes in the same place mean: change the design.

## What we do and why
| Lesson | What happened |
|---|---|
| **1. Old rules OR new view** | A cleaner parser replaced the way each rule cut a command. Own tests green, replay green. A reviewer found four critical losses, and two more after the repairs. The version that shipped keeps the old rules word for word; the parser may only add refusals |
| **2. Count lost refusals, not passed tests** | 20,916 inputs built from the test rows in 24 shapes, plus 75,627 real calls: 0 lost. With one rule taken out on purpose the same test reports 878 lost, so it can fail |
| **3. Real calls alone prove little** | Nobody writes a dangerous command in normal work. The replay of real calls found false blocks; only the made-up shapes found holes |
| **4. Exemptions are holes** | "Text that only reads may pass" was tried twice and removed twice, after more than 20 and then 27 ways round it. The second one had rescued 0 of 447 real calls |
| **5. Fix the misreading** | A false block usually has a small cause: a word in a quotation counted as a command. Correct the reading. Do not add "unless …" |
| **6. False blocks have a price** | In one month 33 of 62 refusals stopped good work. People and agents learn to work around a guard that cries wolf |
| **7. Allow only what you can prove** | An exemption tied to a missing word or to a command's name is beaten by a variable, a function or a file with that name. Tie it to one complete command in one exact form |
| **8. Judge after rewriting** | A hook that repairs commands can create a new one. The result goes through the same check |
| **9. Same check for every shell** | Our first guard read Bash only. The same command through PowerShell passed |
| **10. Watch the watcher** | One command that must be refused is sent to the guard each day. If it passes, that is the first line of the status report |

| **11. A look-up that finds nothing is not a failure** | `grep`, `diff` or `ls` as the last command ends with 1 when there is nothing to show, and the whole call turns red: 226 of 1,433 red calls in one week. Our hook now adds an `echo` of the status, only when the last command does nothing but look up. Never add `\|\| true`: it hides a failed build |
| **12. Count the hook's own work, not the clock** | A time budget on the wall clock refused harmless commands whenever the PC was busy. It counts the hook's own processor time now, with a wide limit on the clock behind it |
| **13. A renamed tool silences a hook** | A matcher held the old name of a tool. The hook did nothing for 12 days and nobody saw it. Check once a day that each hook has run, and judge its product, not its log line |
| **14. Tests of a hook stay out of the live logs** | Our test suite wrote into the log that the audit counts. Give every log folder a variable and set it in the tests |

### Two rounds of holes mean redesign
Three examples from one week. Each round had new findings until the design changed:
| Check | Patched | What ended it |
|---|---|---|
| Is this link allowed? | 5 rounds | build the link from its trusted parts instead of judging the text |
| May this agent change that value? | 4 rounds | the agent may object, but no longer write |
| Is this lock file stale? | 4 rounds | never delete it; report and stop |

The pattern: a filter guesses from outside. Take the decision away from the text: use trusted parts, take away the right to write, or stop and ask.

## How it works inside
**Input and answer.** A `PreToolUse` hook gets one JSON object on standard input and prints one:
```python
import json, sys
event = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))      # a byte-order mark switched off our hooks once
command = event.get("tool_input", {}).get("command", "")
reason = judge(event["tool_name"], command)                           # your rules; None = no opinion
if reason:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
sys.exit(0)
```
Print the decision and exit 0. We first used exit code 2 alone, and a wrapper shell turned it into 1, which means "error, go on". Say in the reason **what to do instead**; a refusal without a way forward is tried again in another shape.

**Settings.**
```json
{"matcher": "Bash|PowerShell",
 "hooks": [{"type": "command", "command": "C:/path/to/pythonw.exe", "args": ["-S", "C:/path/to/guard.py"], "timeout": 60, "onFailure": "block"}]}
```
`command` with `args` starts the program without a shell. The matcher is one string.

**Time limits under load.**
- The limit of the hook must be longer than the sum of the limits inside it. Ours was shorter once: a check of 15 s inside a hook of 10 s, and the command ran unchecked.
- Give the hook its own budget: length, number of statements, seconds. Over the budget the answer is "refuse and split the command", not silence.
- Hooks of one event run at the same time, so 60 s costs nothing on a normal day. On a busy PC it decides whether your guard exists.

**Fail open or closed?**
| The hook | When it fails | Why |
|---|---|---|
| protects something you cannot get back | closed: `"onFailure": "block"`, on the shell tools only | one lost call is cheaper |
| checks file edits | open, with a loud log line | otherwise you cannot repair the hook with the tool it blocks |
| runs on every prompt, adds hints, writes logs | open | a hint is not worth a stopped session |

Test it: rename the script, run a harmless command, look at the result. Then put it back. `onFailure` needs Claude Code 2.1.295 or newer. Closed has a price: a harmless command was refused on a day when the PC was starved.

**The replay test**, the part most guards lack:
```python
lost = [c for c in recorded + wrapped_rows if old.judge(c) and not new.judge(c)]
assert old_refusals > 1000, "the input proves nothing"
assert not lost, lost[:5]
assert count_lost(new_without_one_rule) > 0, "this test cannot fail"
```
- `recorded`: all shell calls of your session files of the last weeks. They stay on your machine, and you delete the copy afterwards: commands can hold secrets.
- `wrapped_rows`: every row that must be refused, inside a variable, a function, a loop, a pipe, a nested shell, a heredoc.
- When a rule is loosened on purpose, name the exception with a fixed pattern. Never build it from the patterns of the new guard: then a mistake excuses itself.

**Changing it while it runs.** Work in another checkout. Compile, full test, replay, then one rename over the live file. For less than a minute a half-written guard once let everything pass.

## When it fits, when it does not
| Rule | Best place |
|---|---|
| "Never push to the main branch by force" | branch protection on the server; a hook as the friendly first answer |
| "Never read this folder" | a permission rule in the settings |
| "This command shape fails here" | a hook that rewrites it |
| "Ask before you send something" | an instruction plus a hook that wants a word only a person writes |
| "Write clean code" | an instruction; a hook cannot judge it |
| A rule the company sets | managed settings, owned by IT |

## Take only this piece
1. **See what is there:** `/hooks`, and `claude --debug` for what each one answers. If policy allows managed hooks only, stop here and ask IT (`docs/howto/39-when-a-policy-blocks-you.md`).
2. **Choose one rule** that has cost you something. Write five commands that must be refused and five similar ones that must pass.
3. **Write the hook** from the block above. Test it by hand: `Get-Content row1.json | py -3 guard.py`. Expected: one JSON line with `deny` for the first five, nothing for the others.
4. **Back up `settings.json`**, add the entry, start a new session, ask for one refused command. Expected: Claude reports your reason.
5. **Break it on purpose:** rename the script and see what happens. Decide about `onFailure`.
6. **Read the refusals** after a week. Every false one gets a row.
7. **Undo:** restore the settings file, start a new session.

## With GPT / Codex
Codex has its own approval modes, sandbox and hook format; this settings block does not work there. The lessons and the replay test do. Prefer its sandbox for "may not write there".

## Tried and dropped
| Idea | Result |
|---|---|
| Hide secrets in tool output with a hook | three rounds of repairs: keys still got through, harmless text was damaged, and a file read and written back lost data |
| An exemption for journal and commit texts by "no dangerous word near it" | 10 forms got through in the first review |
| A server process that keeps the guard warm | when it is down, everything passes or everything stops |
| A new parser instead of the old rules | see lesson 1 |

## Known limits
- A guard that reads command text stops accidents and careless agents. It does not stop an attacker: a script already on the disk is not read.
- Our numbers are zero **lost** refusals. They do not say how many bad commands both versions let pass.
- Rows written by the author of the rule miss what the author did not think of. That is why a second reader, best on another model, gets the diff ([code review](code-review.md)).

## Sources
- [Hook and guard tests](../evidence/hook-and-guard-tests.md), [code review tests](../evidence/code-review-tests.md) section 4.
- [Hooks reference](https://code.claude.com/docs/en/hooks), read 2026-12-23: exit codes, time limits, `onFailure`, parallel hooks.
