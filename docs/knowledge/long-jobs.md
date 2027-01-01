---
title: Hand over a whole job and get a checked result
topic: quality
summary: How to let Claude Code finish a whole job alone (autonomous loop, /goal, a lead with workers and a reviewer) when a script and not the agent decides that it is done - design, limits, test runs, cost, and when a plain question is better.
when: You want to give one goal, leave, and find a finished and checked result.
status: current
tested: 2026-12-25
evidence: docs/evidence/long-job-tests.md
applies_to: [claude-code]
take: [extras/skills/mission]
---
# Hand over a whole job and get a checked result

## In short
- Claude Code's own `/goal` keeps a session working until a condition holds. We added one skill, `mission`, and one script. **The script says when the job is over; the agent never does.**
- Seven trial jobs: five ended right the first time round, one larger build ended right after two cut-offs, one stopped at the usage cap and said so. No false "done". Seven is few.
- It is slow and dear for a question (37 minutes against a few). It pays when the result has to be right without you.
- It gives no new rights. What needs a person's yes waits for the person.

Start line, typed by you: `/goal mission: <what you want>. Until MISSION END.`

## What we do and why
| Rule | Why |
|---|---|
| Your words are stored word for word, and the goals behind them are written down and judged | An agent checks its own reading of the task, not the task |
| "Done" is a list of 2 to 8 items, frozen before the work: commands that must pass, and questions for a reviewer | A list written afterwards fits whatever was built |
| A fresh agent attacks the list before it is frozen | "How could every item pass and the user still be unhappy?" finds the missing item |
| A list that already passes before any work is refused | It proves nothing |
| Checks may only read; when an output changes during a check, all commands fail | A check that writes can make its own pass |
| The reviewer gets a fixed prompt with a code; the script reads the verdict from that agent's own transcript | The lead cannot reword, steer or quote a verdict |
| Any change to the result voids the verdict | Otherwise the last edit is the unchecked one |
| Nobody checks their own piece | Separate agents found over a dozen faults that the maker's own tests missed |
| Limits: 24 hours, 40 helpers, 6 review rounds, 6 failed attempts, 90% of the weekly plan | A net for a job gone wrong, not a plan |

## How it works inside
One folder per job: `task.md` (your words), `done.json` (the list), `log.md` (the board every worker reads), `run.json` (state). The script prints one last line, and only that line counts:
```text
MISSION OPEN 2/4 name attempt=1/6        go on
MISSION END DONE 4/4 name                every command passes now and the reviewer passed this exact state
MISSION END BLOCKED|BUDGET|STALLED ...   only you can go on | a limit is reached | six attempts without progress
```
`/goal` looks for `MISSION END`, so a lead that wants to stop early is sent on.

## When it fits, when it does not
- **Fits:** a build with tests, a comparison where every number must be looked up again, a clean-up over many files.
- **Does not fit:** one question, one small fix, work where you want to choose at each step, anything that is mostly approvals.
- **Workers side by side** pay from three pieces that do not need each other. In our one run without them the lead did four parts in a row and hit the cap; the version with parallel workers as the default has no larger trial yet.

## Take only this piece
1. Look: is there a command here that already does this (`/goal` alone, a team skill)? Then compare, and keep the better one.
2. Copy `extras/skills/mission/` to `~/.claude/skills/mission/`.
3. Fit it with variables, not edits: `MISSION_REVIEWER`, `MISSION_ATTACKER` (names of your own agents), `MISSION_GUARD` (your hook script). What you may change freely and what has to stay: [Make the kit your own](make-it-your-own.md).
4. Check: `python -X utf8 ~/.claude/skills/mission/scripts/test_mission.py` ends with `OK` (about a minute). Then one small real job.
5. Undo: delete the folder.

## With GPT / Codex
The idea carries over; the script does not. It reads Claude Code's transcripts to prove who gave a verdict.

## Tried and dropped
- **An own stop hook plus four shared hooks.** More parts than `/goal`, and a mistake in it holds every session.
- **The lead writes "done" itself.** That is the fault the whole design is there to remove.
- **Workers write to the board themselves.** Six parallel appends lost 4 of 900 lines on Windows; now only the lead writes.

## Known limits
- A left-over background process (a server, `tail -f`) makes `/goal` wait.
- A job can be cut off without a hand-back by a safety filter, a full memory or a usage limit. The folder survives; say "continue".
- The commands in the list are started by the script, so your hooks and permission rules do not see them one by one. That is why nothing runs until you have read them and said yes, or `MISSION_GUARD` names your hook. A job folder that came from somewhere else starts nothing either. This stops a foreign folder and a careless agent, not one that sets variables or writes transcripts on purpose.
- The typed yes is read from the transcript. A Claude Code version that does not mark typed messages never finds it (2.1.354 does): then set `MISSION_GUARD`.
- Passing tests are weak proof: 25 green tests of this script hid ten ways to a false "done", and the next 36 hid ten more. A fresh reviewer found them.

## Sources
[Tests of long jobs](../evidence/long-job-tests.md) · [METR on agent teams at Anthropic, 2026-12-22](https://metr.org/blog/2026-12-22-anthropic-alignment-assessment/) · [Work with subagents](subagents.md)
