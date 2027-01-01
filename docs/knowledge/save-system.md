---
title: The save system
topic: memory
summary: How a session saves what it learned into Markdown notes (journal, one writer with 3-way merge, the user's words verbatim, caps, credential scan, background push), what it costs, what it loses, and what we dropped.
when: Work runs for weeks over many sessions. For one project a single notes file is enough.
status: current
tested: 2026-12-22
evidence: docs/evidence/save-tests.md
applies_to: [claude-code, codex]
take: [plugins/workbench-kb/scripts/save_driver.py, plugins/workbench-kb/skills/save/SKILL.md, instructions/rules/memory-protocol.md]
---
# The save system

## In short
- The **session writes its own notes**, because it knows what mattered. A script does everything mechanical: locks, merge, limits, scan, index, push.
- Notes are plain Markdown. A short state file for running work, a journal that only grows, one note per topic, one history file per area.
- If switched on, the session gets **the user's own messages, word for word** before writing. Rules are quoted, not retold.
- A second model that writes or proposes notes was built, tested and dropped: 30 of 45 answers right with it, 29 without.

## What we do and why

| Finding | Number | What follows |
|---|---|---|
| A save takes | 72 s (median of 29), 66% of it the model | cutting script steps hardly helps; push and index go to the background: 9 s to 0.3 s |
| Lasting statements of the user in no note | 17 of 486 (3.5%) | list the user's messages at each save (opt-in); keep journal entries 90 days, not 7 |
| Kept, but weaker than the user said it | 17% | copy the words with the date |
| Questions about old sessions answered from the notes | 71% right, 25% partly | what is missing is mostly a detail squeezed out: write more short lines |
| Wrong lines in notes the session wrote | 5.7% | numbers and names come from the log, not from memory |

Tests, samples and what was wrong with them: [save tests](../evidence/save-tests.md).

## How it works inside

**Files**

| File | Holds | Who writes |
|---|---|---|
| `<area>/HOT.md` | current state, decisions, known errors of one area | the session |
| `<area>/<topic>.md` | one topic, short dated lines | the session |
| `<area>/history.md` | one record per session, only added to | the session |
| `active-context.md` | work in progress over all sessions, 8 KB at most | **only the script** |
| journal (`inbox.jsonl`) | one line per event, only added to | the script, any time |
| daily log | one line per save | the script |

**One save**
```
--inbox-add "status, open points, which note"      any time during work; appends never collide
--pre    look at sizes, roll old history over, snapshot, list the user's messages, print the steps to do
         the session writes notes and a draft of active-context
--ac-write draft --base <snapshot>                 3-way merge under a lock
--post   scan for credentials > check sizes > stamp dates > daily log > metrics
         then in the background: index > commit > push > check that it arrived
```

**Why each part is there**
- **Journal.** Several sessions run at once. Each adds lines; the next save of any session folds them in. An entry stays on offer until a save has completed with it.
- **One writer with a merge.** `active-context.md` is the one file all sessions share. The script merges three versions (yours, the common start, the live file) with `git merge-file`. A session that wrote in between
  loses nothing. The same line changed twice gives a conflict file and a non-zero exit, never a silent choice. Direct edits are blocked by a rule in the settings.
- **The user's words (opt-in).** Off by default; `"save_said": true` or `SAVE_SAID=1` switches it on. The list has typed messages, messages typed while a turn runs, and picks in dialogs. Those last two are stored apart from normal messages; reading only the normal ones missed 28%.
  Pasted text is left out. A message that speaks of a login is **withheld whole**: every attempt to cut out only the password let some wording through. It knows login words in English, German, Spanish, French, Italian, Portuguese and Polish; a password in another language, or with no such word, is listed as typed. A list older than a day is removed at the next `--pre` of another session. If a session is shared, mark who is typing, or one person gets the other's rules.
- **Contradiction warning.** From lines such as `SUPERSEDED (date): was X, now Y` the script learns the retired values. If a note you just saved states X outside such a line, it warns. It never blocks and never edits.
- **Limits, and demote instead of shorten.** When a `HOT.md` is full, a whole entry moves to `history.md`: added there, read back, and only then removed. Before this rule models shortened entries until the
  error code or the product name was gone.
- **Credential scan.** A gate: with a finding the save stops (exit 3). It scans the files named in `--files`, so name all of them.
- **Background part.** Everything that can refuse runs first and in front of you. Index and push run detached and write a record: running, done, or what failed. The next `--pre` shows a failure until a later run has repaired it.
- **Locks.** An operating-system file lock, freed when its owner dies. Files are written to a temporary name and swapped in.

In the kit: `plugins/workbench-kb/scripts/save_driver.py` (steps), `kb_audit.py` (limits), `kb_demote.py`, `savelock.py`, `secretscan.py`, `kb_facts.py`. `save_driver.py --help` lists what your copy has:
the word list, the contradiction warning and `--bg` came with the December 2026 update.

**The kit differs from ours on purpose:** it never pushes unless you pass `--push`, and it keeps locks and state outside the notes folder.

### What reviews found in it, and the lessons
Tests were green each time. A second model that ran the code found:

| Fault | Lesson |
|---|---|
| A hung background process made every later save fail, in every window | reading a status must never depend on deleting a file |
| The push reported success, but the commit had not arrived | ask git whether your commit is on the server; do not trust the exit code of a script |
| A new "compaction pending" flag was deleted by an older background run | do everything that changes state in front; detach only what can be repeated |
| An index run killed half-way left a note unsearchable for good, because its checksum matched | after a crash, compare content, not only checksums |
| A backup that removed a stale git lock could commit an empty tree | a program never removes a git lock by itself; it stops and tells you |
| Half of a merge was committed by the backup | stop at any unfinished merge, rebase or stash |
| The test suite inherited the live session's id and started 31 paid runs | tests remove session variables first; paid calls need an explicit go |

## When it fits, when it does not
- **Fits:** weeks of work over many sessions, several windows at once, facts that change, notes a human also reads.
- **Too much:** one project, one window. There Claude Code's own `CLAUDE.md` and [auto memory](https://code.claude.com/docs/en/memory.md), or a single `NOTES.md` in the repository, will do.
- **Already have a save of your own?** Keep it. The three ideas worth taking are: the user's words verbatim, mark old facts instead of overwriting them, and move entries out instead of shortening them. All three work without our scripts.

## Take only this piece
1. **Look:** where do your sessions keep knowledge now? Is that folder in git, and where does it push to? A folder that syncs or pushes must hold no secrets and nothing your employer keeps inside.
2. **Back up** that folder.
3. **Smallest step, text only.** Add to your instructions: "Before you compact or stop, write to the notes: decisions with the reason, rules in the user's own words with the date, exact numbers, paths and ids, what is open."
4. **The scripts:** follow [guide 10](../howto/10-save-session-knowledge.md). Compare with your own version before you copy: `git diff --no-index <yours> <KIT>/plugins/workbench-kb/scripts`.
5. **Check:** `save_driver.py --pre` prints JSON with a `next` list and changes no note except rolling over a full history file. Then run `--post`; expected: exit 0 and an empty or absent `action_required`.
6. **Two windows:** run `--inbox-add "test"` in both, then a save in one. Both lines must be in the window it offers.
7. **Undo:** remove the skill or plugin. The notes are plain files and stay.

## With GPT / Codex
The scripts are the same; run them from the shell and copy the skill's steps into a Codex skill or `AGENTS.md`. Differences:
- Without `CLAUDE_CODE_SESSION_ID` the driver takes the newest pending flag as its own. With several Codex windows, save one at a time.
- Listing the user's messages reads Claude Code's transcripts. Codex stores sessions in another format; that part does not work there.
- Codex has its own [memories](https://github.com/openai/codex/blob/main/codex-rs/memories/README.md): a background job that extracts from idle sessions. We have not tested it.

## Tried and dropped

| What | Result | Why dropped |
|---|---|---|
| A background model writes notes after each save | 66% right, like the session; 0.6% wrong lines against 5.7% | reviews kept finding ways to get a forged rule, a password or a private line in |
| A second model lists what is missing, a judge takes lines | 30 of 45 against 29 | no gain, $0.17 to $0.30 a save |
| Cheaper writers: Sonnet 5.6 medium, Haiku 5.5 | 53% on 20 sessions; 38% on 4 | too much left out |
| A nightly sweep for lost statements | 1 of 4 live hints was lasting; ten defects in review | replaced by the word list |
| A hook that repeats the user's words after compaction | Claude Code does it since 2.1.345 | [compaction](compaction.md) |
| Splitting notes into "now" and "log" pages | no gain for readers | [notes search](notes-search-and-rag.md) |

## Known limits
- Whether the list of the user's words raises later recall is not measured.
- A session closed without a save is not looked at any more. Its transcript is all there is; Claude Code deletes transcripts after a time you can set (`cleanupPeriodDays`).
- The contradiction warning knows ids, versions, prices and domains, not plain words.
- The list of the user's words hides login lines by English words only ("password", "token"), and it reads Claude Code's transcripts only, not Codex's.
- All tests come from one person's sessions.

**Sources:** [our tests](../evidence/save-tests.md) · [Claude Code memory](https://code.claude.com/docs/en/memory.md) · [Codex memories](https://github.com/openai/codex/blob/main/codex-rs/memories/README.md), read 2026-12-23
