# Runbooks

Procedures for the moments that are not day-to-day work: a re-imaged or replaced laptop, leaving a project,
leaving the organisation, a bad upgrade, a guard that blocks everything, and the monthly look at the setup. Each step uses commands that exist in this release; the guides named here
have the full syntax.

**Legal hold:** if a legal hold or preservation notice may cover your work, do not purge, uninstall, re-image or
delete anything (the knowledge base, captured copies, transcripts, journals, session transcripts) until the team that
issued it tells you in writing that you may.

Diagnostics for IT: `py -3 <KIT>/bootstrap/setup.py doctor --bundle support.zip` (redacted: no notes, no tokens).

## 1. Re-image or a new laptop
Before (on the old machine, if you still have it):
1. `py -3 <KIT>/bootstrap/setup.py backup` writes knowledge-base notes and curated configuration to `<DATA>/backup/`.
   When `<DATA>` is in the work OneDrive, the knowledge base and captured copies are already there.
2. Copies you kept local on purpose (`<WB>/capture/local/`) are not in the work cloud: move them or let them go.
3. The search index, the embedding model and the capture browser profile are not backed up. The first two are
   rebuilt; the profile holds sign-in cookies and is never copied.
4. Look at the backup as an outsider: restore it into an empty folder (step 2 below) and compare the number of files. For your own
   files copied to another drive compare SHA-256 sums (`docs/knowledge/laptop-audit.md`). Give the old machine away only after that.
After (on the new machine):
1. Install as on day 1 (`IMPORT.md`), with the same `--data-root` if you chose one.
2. Inspect the backup first: `py -3 <KIT>/bootstrap/setup.py restore <zip> --to <empty folder>`. Then apply it:
   `py -3 <KIT>/bootstrap/setup.py restore <zip> --apply`. Settings files (whose hooks run code) are restored only
   with `--restore-settings`, after you have read them.
3. Let setup rebuild the index; sign in to capture again with its `login` if you use it.
4. `py -3 <KIT>/bootstrap/setup.py doctor` exits 0, and `/hooks` lists the workbench hooks.

## 2. Leaving a project
1. Hand over what the project needs (decisions, open items, notes) through the project's own channels: its
   repository, wiki or tracker. The knowledge base is your working memory, not the project's record.
2. Remove the project's libraries from `find` (`remove-root <label> --purge`), its capture scope entries, and its
   captured copies and meeting or mail copies (guide `docs/howto/32-purge-indexed-or-captured-data.md`).
3. A separate profile for the project: `py -3 <KIT>/bootstrap/profile.py remove <name>`; add `--purge-kb` to delete
   its knowledge base once the handover is done.
4. Sign out of the project's hosts (`gh auth logout --hostname <host>` and the like).
5. Search your knowledge base for the project's name and move or delete notes that belong to it.

## 3. Leaving the organisation
1. Check for a legal hold first (top of this page). If one applies, stop here and ask.
2. Hand over work notes as your manager or the offboarding process asks.
3. Purge what the kit holds on the laptop (guide `docs/howto/32-purge-indexed-or-captured-data.md`): captured copies,
   meeting and mail copies, every `find` root, then sign out of capture and ingest.
4. Uninstall: `py -3 <KIT>/bootstrap/install.py --uninstall --apply` (`IMPORT.md`, "Removing
   everything"), sign out of Claude Code (`/logout`) and of every git host.
5. `<DATA>/` is left in place by the uninstall; delete it or leave it as the offboarding process says.

## 4. An upgrade made things worse
1. Stop after the first bad sign. Write down what changed, from which version to which.
2. Go back one thing at a time: the settings file from its backup, `claude plugin disable <name>`, `claude mcp remove <name>`, a kit
   piece from the copy you made before you took it. Claude Code itself: IT may own the version; ask before you change it.
3. Open a new session. Hooks, agents and settings load at session start, so an old window proves nothing.
4. Check with something that failed before, not with "it starts".
5. Write one line where you keep decisions: tool, version, "rejected", why, date. Otherwise you will try it again in a month.
   How to avoid the next one: the gate in `docs/knowledge/infrastructure-upkeep.md`.

## 5. A hook blocks every command
1. Read the reason in the message. A policy of your organisation is not a fault: stop and use `docs/howto/39-when-a-policy-blocks-you.md`.
2. Your own hook: open `settings.json` in a normal editor, not through Claude, and look at its entry. `"onFailure": "block"` means that a
   crash or a time-out blocks, too.
3. Run the hook by hand with one harmless event and read the error:
   `printf '{"tool_name":"Bash","tool_input":{"command":"echo hi"}}' | py -3 <your-hook>.py; echo $?`
4. Put the last good version of the script back. If there is none, take the entry out of `settings.json`, repair the script outside the
   live folder, test it, and put the entry back. Do not leave it out for "later".
5. Start a new session, then send one command that must be refused. It has to be refused again.
   Why this happens and how to test for it: `docs/knowledge/hooks-and-guards.md`.

## 6. Once a month
| Look at | Command | Do something when |
|---|---|---|
| The kit and its checks | `py -3 <KIT>/bootstrap/setup.py doctor` | a row is not OK |
| Versions and backups against what you want | `py -3 <KIT>/docs/knowledge/assets/stack_status.py <your stack.json>` | a line is red |
| Repeated errors | `py -3 <KIT>/tools/error-mine/error_mine.py --since <last look>` | a group has hits in two or more sessions |
| Your instruction files | `/workbench-core:setup-audit` | something is dead, doubled or too long |
| The disk | `powershell -NoProfile -File <KIT>/docs/knowledge/assets/laptop_audit.ps1` | less than a tenth is free |
| Restore of the backup | guide `docs/howto/13-run-the-doctor-and-backups.md`, step 5 | every time |

Session files are deleted after a month by default (`cleanupPeriodDays`), and after 14 days with the corporate profile: there, look at repeated errors every two weeks.
