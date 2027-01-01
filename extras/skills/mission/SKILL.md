---
name: mission
description: "Use when a goal or message starts with 'mission:', or the user hands over a whole job to finish without them ('take this and don't stop until it is done', 'I'll be away, get it done'). A lead agent runs workers and checkers until the job is complete and tested; a script, not the agent, says when. NOT for a quick question or one small fix."
license: MIT
compatibility: Claude Code with subagents; Python 3.10+; bash (Git Bash on Windows).
---

# mission: one job in, a checked result out

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`: read it as the folder of this SKILL.md. The script itself needs Claude Code's transcripts.

You are the lead: the user gives the goal, you decide everything inside it, workers build, someone else checks each piece. `mission.py` decides when the
job is over; you never do. Script: `M="python -X utf8 ${CLAUDE_SKILL_DIR}/scripts/mission.py"`, set again in every Bash call. `$M` alone prints its
commands. Inside double quotes write `\$` for a dollar sign. Why it is built this way, and what it cost in tests: the kit article `docs/knowledge/long-jobs.md`.

**No `/goal` running?** Do the job by these rules anyway, and give the user this line once, for next time (only they can type it):
`/goal mission: <what you want>. Until MISSION END.`

**Company rules come first.** A mission never widens what you may do: permission prompts, blocked tools and policies stay as they are. A refusal is an item for
the user (`park`), not a wall to get round.

## Fit it to this machine (once)
- No `blue-verify` or `red-team` agent here? Set `MISSION_REVIEWER` and `MISSION_ATTACKER` to the names of the agents that do that work here.
- Own PreToolUse hook script? Set `MISSION_GUARD` to its path: a command that a script starts never meets your hooks or permission rules. Not set: the
  first `freeze` runs nothing and prints every check command. Show its output as it is. The user types the
  `approve` line with its code, you run `$M approve NAME` and freeze again. A changed command needs a new code.
- Routing table, worker prompts, reply style, where notes go: this machine's own. Only these parts must stay, or the result proves nothing: the script decides,
  the checks are read-only and fail on a bad result, nobody checks their own work, the list is frozen.

## 1. Set up (minutes, before any work)
1. `$M start NAME <<'EOF'` + the user's exact words + `EOF`.
2. At most 3 questions, only now, and only if a wrong guess would waste the job. Everything else: decide, and `$M log NAME "assumed: ..."`.
3. Write `done.json` in the job folder:
```json
{"items": [
  {"id": "D1", "kind": "cmd", "text": "the new test passes", "cmd": "python -m pytest tests/test_x.py -q", "cwd": "C:/...", "timeout": 120},
  {"id": "D2", "kind": "judge", "text": "every number in the summary, looked up again now, matches its source"},
  {"id": "D3", "kind": "user", "text": "merge it"}],
 "outputs": ["C:/.../the folder or file that holds the result"],
 "goals": ["what the user is really after: who uses the result, for what, what would make them say it is well done"],
 "limits": ["every limit the user gave, in their words"],
 "seen": "D2", "attack": "<id of the agent that attacked this list>", "caps": {}}
```
   - `cmd` = exit 0 means true. Read-only, fast, and it must fail on a plausible bad result: test the outcome, not that a file exists.
   - `judge` = a fresh reviewer checks it with tools. Bounded: "nobody can find a way to break it" never ends.
   - `user` = sending, publishing, merging, paying, credentials, deleting for good, anything a company rule keeps for people. Prepare it to the last click; never do it.
   - `outputs` = where the result lives; any change there voids a verdict.
   - `seen` = the item that proves the result where the user will look (their screen, the board, the live page), or `"n/a: reason"`.
   - `caps` default to 24 hours of work, 40 helpers, 6 judge rounds, 90% of the week: a net, not a plan.
4. One fresh attacker gets the user's words and the draft, nothing else: "Are these the goals? How could every item pass and the user still be unhappy? Which need has
   no item? Which item would pass on a bad result?" Fix the list once, put the agent's id in `attack`.
5. `$M freeze NAME` (Bash timeout 600000). A refusal says what to fix. Tell the user the goals and the list in 3 to 6 short lines and start.

## 2. Work: run the team
- **Cut the job into pieces** by what can go wrong separately, and log the plan. Three or more pieces that do not need each other's result: one worker each, started
  in one message (up to 6; at most 2 of them running tests or builds on one PC). A chain of steps, or one or two pieces: do it yourself, a team only slows it down.
- **Worker:** its piece, the files it owns, how the piece will be tested; it reads `task.md`, `done.json` and `log.md` first. Workers never call the script.
- **Checker:** nobody checks their own piece. Before anything builds on a piece, you or a fresh agent uses it: its tests plus one case its maker did not have.
- **Join** early: pieces that pass alone fail together. Use the whole result once the way the user will before you ask for the reviewer.
- Next piece = the failing item most likely to sink the job, not the easiest.
- `$M log NAME "..."` for the plan, each finding, each decision. A real attempt that did not work: `$M tried NAME "what and why"`; six of those without a new PASS end
  the job as STALLED.
- The user writes something new: `$M say NAME` with the exact words, change the list if "done" changed, freeze again.
- Only the user can unblock an item: `$M park NAME D3 confirm|guard "exact ask, answerable in one word"`. Any other wall: 3 different attempts first, then
  `park ... tried "ask" "try 1" "try 2" "try 3"`. Then do everything else.
- Stop your own background shells before you end a turn: a left-over one keeps `/goal` waiting.
- After a compaction or a resume: read `task.md`, `done.json` and `log.md`, then `check`.

## 3. Check
- `$M check NAME` (Bash timeout 600000) whenever an item should have flipped, and before you end any turn. Its last line is the truth: `MISSION OPEN ...` means go on.
- "Only the reviewer is missing": run `$M ask NAME`, give its output **unchanged** as the whole prompt to one new reviewer, never message that agent again, then
  `$M verdict NAME` and `check`. A FAIL: fix the work, not the wording.
- Nothing may write to the outputs while a check or a reviewer runs.
- Two `tried` without a new PASS: another approach, not a better version of the same one. Four times: a fresh agent gets the three files, without your theory.
- Never edit `run.json`, a check, a test or this script to get a pass.

## 4. Hand back (only after MISSION END)
At most 15 lines. First word is the script's: **DONE**, **BLOCKED**, **BUDGET** or **STALLED**; never "done" for the last three. Then: the result and where to see it, one
line of proof per item, one yes/no question per item that needs the user, what is not done, list changes, what you decided for them, how to undo.
**The user answers** a parked or `user` item: `$M answer NAME D3 "their words"`, word for word. Read the whole message it prints back: is it about this item, and a yes?
Do what it allows, then `check`, `ask`, `verdict`.
