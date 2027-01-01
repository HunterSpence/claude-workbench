---
title: Keep an agent setup current and healthy
topic: machine
summary: Upkeep of a Claude Code or Codex setup - desired versions, inventory, one status command, nightly regression suite, red list, verdict ledger, weekly tool radar and an upgrade gate - and a small version for one laptop.
when: You change your agent setup often, or it runs on several machines.
status: current
tested: 2026-12-22
evidence: docs/evidence/speed-tests.md
applies_to: [claude-code, codex]
take: [docs/knowledge/assets/stack_status.py, docs/knowledge/assets/stack.example.json, plugins/workbench-core/skills/setup-audit]
---
# Keep an agent setup current and healthy

## In short
- "Infrastructure" here means the agent setup itself: Claude Code or Codex, plugins, skills, hooks, instruction files, notes, helper tools. Not servers.
- Write down **what you want** (versions, checks), measure **what you have**, and let one command show the difference. A check that did not run is a red line, never "fine".
- Every upgrade goes through the same gate: known holes, three days of age, scan, trial, tests, record.
- Record what you **rejected** and why. That list saves more time than the list of what you use.
- For one laptop a file of 15 lines and one script are enough: [`stack_status.py`](assets/stack_status.py).

## What we do and why
| Part | What it holds | Why it exists |
|---|---|---|
| Desired versions, one YAML file | 57 components: id, kind, source, wanted version, how to measure it, waiting days, checks, owner | the one home of "which version should this be" |
| Inventory, daily | the installed version of each, as data; the difference is called drift | an auto-updater moved Claude Code past our waiting time in the middle of a session; the drift line showed it |
| Regression suite | 357 small tests of the setup, 108 more written down but not built; 119 rows have a control that must fail | settings, hooks and skills break without an error message |
| Nightly run | 108 of them under a memory limit of 2 GB and 14 minutes | you read one line in the morning |
| Red list | everything that is failing or waiting now, computed from the files above | nobody keeps a hand-written list true |
| Verdict ledger | one line per tool or idea: adopted, rejected, deferred, and why | the same tool comes back every month under a new headline |
| Status command | all probes at once, ranked | next section |
| Weekly radar | new releases, security notes, new tools | below |

### The status command
It ran as a list of eight commands in a skill. The model ran them one after another (33 s), read 6 KB and applied the rules in its head. Now one script starts all probes at the same time (6 s), applies the rules in code
and prints four lists: **RED** (broken, fix first), **WARN** (needs a decision or is getting old), **DO NOW**, **UPGRADES**. The rules that matter:
- A probe that dies, hangs or prints nonsense is itself a RED line.
- A probe that was skipped is named ("not checked: network").
- The guard's canary comes first: one command that must be refused is sent to the guard, and must be refused.
- Model pins older than the newest model we hold a price for are a warning.

### The ledger, in numbers (2026-11-06 to 2026-12-22)
127 verdicts: 49 adopted, 56 rejected, 20 deferred, 2 without a result. Examples that carry over:

| Adopted | Why |
|---|---|
| Release age of 3 days for packages, 7 for plugins and skills | others find a bad release first |
| Blocking force pushes and branch deletion on the server | the local guard is not the only lock |
| Pin follows what is measured | a pin nobody has checked is a wish |

| Rejected | Why |
|---|---|
| Rules and skills written by the model on its own | they repeat one incident as a law; a published test found no gain from self-made skills |
| A knowledge-graph engine for the notes | no gain over keyword search at our size |
| Hiding skills to save tokens | the right skill was loaded less often |
| A language-server plugin | 11 to 19 percent more cost, no better results in a published test on our models |
| Panels of several judge models | published tests: about seven times the tokens for the quality of the best single judge |

### The weekly radar
A job reads release feeds, advisories, vendor posts and a few communities, and a model ranks what is new **for the tools we run**. What we learned:
- **We watched the wrong list.** Of 40 things we adopted or should have and that were public in time, the weekly top ten had shown 11. Our list of tools in use lacked every third-party skill. Add a line the day you install something. After the
  rebuild, 23 of 24 test items reached the model; before it was 6.
- **A security note about a tool you use is never dropped**, not by a score, a filter, a duplicate check or a length limit. If no headline carries it, it goes into a list of its own. "Already patched" means the
  **lowest** version you run anywhere is patched. A second reviewer found six ways our first version could still lose one.
- **Only trusted sources get a link.** Trust is written down per source (the project's own releases, the advisory database). A comment on the internet about a security hole is counted and shown as unverified.
- **No evidence means watch.** On 2026-12-22 we ranked the 15 most promising of 2,232 repositories: 5 "test it", 8 "watch", 2 "skip", 0 "install". Author numbers alone never made it past "test".
- **Most news is noise.** Of 211 items judged again after three months, 9 were a yes, 23 a maybe, 179 a no.
- **A new version alone is not news.** It belongs in the drift list.

### Why the gate is strict
Skills are text that a model obeys. In December 2026 JFrog described [more than 8,000 fake skills](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/) on a skill directory, pushed to its
"hot" list, that installed a Windows data thief. Popular names and star counts prove nothing.

| Gate step | Red means |
|---|---|
| 1. Known holes for the exact version (OSV, GitHub advisories) | stop |
| 2. At least 3 days old, 7 for plugins and skills. A security fix does not wait | wait |
| 3. Scan of the files; read every command it runs. Does it update itself? Does it write settings? | stop, or switch that off first |
| 4. Trial in a throw-away folder with a copy of the data | stop |
| 5. The suite, before and after | go back |
| 6. Record: version, verdict, reason, way back | not done until written |

## How it works inside
**The wanted-state file** (ours is YAML; the small version below is JSON):
```yaml
- id: "claude-code"
  kind: claude-core
  source: {datasource: npm, package: "@anthropic-ai/claude-code"}
  pin: "2.1.354"
  cooldown_days: 3
  gate: [ghsa]
  probe: {cmd: ["claude", "--version"]}
  owner: "who may change this line"
```
**A test row.** The control is the same command with the fault planted; it must fail. Without it a check that can never fail looks healthy.
```yaml
- id: notes-search-finds-a-known-note
  command: py -3 kb_search.py "known phrase" --limit 5
  expect: {rc: 0, stdout_regex: "the-known-note"}
  control: py -3 kb_search.py "phrase that is in no note" --limit 5
  cost: cheap        # cheap = under 5 s and no network, medium, heavy
  nightly: true
```
Results are PASS, FAIL, KNOWN (failed in the baseline, too), TIMEOUT, ERROR (the command is missing), BLIND (the control passed as well), SKIP, NOT-BUILT. Commands run with `pipefail`. The runner refuses rows that
would push, send or delete.

**A ledger row:** `{"date","id","version","verdict","why","evidence_tier","by"}`. Evidence tiers: R0 the author's own numbers, R1 one independent repeat, R2 two or more.

**The advisory queries**, no account needed (GitHub limits anonymous calls per hour and address):
```
curl -s https://api.osv.dev/v1/query -d '{"version":"4.17.15","package":{"name":"lodash","ecosystem":"npm"}}'
curl -s "https://api.github.com/advisories?affects=lodash@4.17.15&ecosystem=npm"
```
The first prints a list of known holes for this old version; `{}` means none known. Neither database lists a skill or a plugin that lives only in a git repository: read that repository's security page.

**Waiting time in the package managers:** npm 11.10 or newer `npm config set min-release-age 3` (days; older versions ignore it without a word), pnpm `minimumReleaseAge: 4320` (minutes), uv `exclude-newer = "3 days"`.

## When it fits, when it does not
| You have | Take |
|---|---|
| One laptop, managed by IT | the small version below. IT owns the versions of Claude Code, Git and Node: write "IT" as owner and only report drift |
| Several machines or people | the wanted-state file in a private repository, inventory per machine |
| A setup you change every week | the suite as well; start with one test per thing that has already broken once |
| A setup you never touch | the status script once a month |
| No time for a radar | subscribe to the releases of the five tools you use most, and to their security notes |

## Take only this piece: the small version for one laptop
1. **See what is there:** `claude --version`, `claude plugin list`, `/hooks`, `/mcp`. Nothing below replaces a tool you already use for this.
2. **Copy** `stack_status.py` and `stack.example.json` from `docs/knowledge/assets/` to a folder of your own, for example `%USERPROFILE%\.claude\stack\`. Rename the example to `stack.json`.
3. **Fill it:** five to ten components with the version you have now; one or two checks (a command that must be blocked, a search that must find a known note); one or two files that must stay fresh (backup log, search index).
4. **Prove the script:** `py -3 stack_status.py --self-test`. Expected: `self-test ok`.
5. **Run it:** `py -3 stack_status.py stack.json`. Expected: `OK: 0 of N checks red`, exit code 0. Then change one `pin` by hand: it must turn red. Put it back.
6. **Add a `verdicts.md`** beside it: date, tool, version, yes, no or later, one reason. Read it before you try a tool.
7. **Run it** weekly, or let a session start with it. Never let it repair anything by itself.
8. **Undo:** delete the folder.

The skill `setup-audit` (`plugins/workbench-core/skills/setup-audit`) does the larger round: status, audit, deep, upgrade. It never runs the kit's own installer.

## With GPT / Codex
Same. The script knows nothing about Claude: put `codex --version` into the file. Codex plugins, MCP servers and `AGENTS.md` files go into the list like everything else.

## Tried and dropped
| Idea | Result |
|---|---|
| Fixing things on a schedule | not done, by rule: the nightly job only reports, a person starts the fix |
| Every new release as news | moved to a separate list. News is for changes that need a decision |
| Versions typed into the radar's list by hand | wrong within a day; four false alarms in one evening. Measure them |

## Known limits
- The full system took weeks and serves a heavy user. The numbers show what it does, not that you need it.
- The scan of a skill finds little on its own. Reading the commands is the real check.
- The suite tests what has broken before. It cannot find a new kind of fault.

## Sources
- Our ledger, suite and radar, counts read on 2026-12-23. Status timing: [speed tests](../evidence/speed-tests.md).
- [JFrog Security Research](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/), 2026-12-21, read 2026-12-23.
- [OSV](https://osv.dev/) and the [GitHub advisory database](https://github.com/advisories).
