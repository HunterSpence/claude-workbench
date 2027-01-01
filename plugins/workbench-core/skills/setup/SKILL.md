---
name: setup
description: "Set up, onboard or keep this machine's workbench healthy: install, USER.md interview, doctor, backup, profiles."
license: MIT
compatibility: Windows or Linux with Python 3.10 or newer and the workbench kit folder.
disable-model-invocation: true
---

# /workbench-core:setup

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

> Python: `${user_config.python}` is the interpreter chosen when the plugin was installed. If it appears
> unreplaced, use `py -3` on Windows and `python3` elsewhere, never the Microsoft Store `python` stub.
> `SETUP` below means `"<python>" "<workbench home>/kit/bootstrap/setup.py"`, where the workbench home is
> `<CLAUDE_CONFIG_DIR or ~/.claude>/workbench`. `PROFILE` is `profile.py` in the same folder.

## Hard stop rule (read first)
A hook, permission, gateway or policy denial, a declined UAC prompt or an HTTP 403 from a proxy means STOP: quote
the message to the user word for word and report it. Never retry by another route, tool or shell, never change an
execution policy, never elevate on your own. Setup's own UAC request is the only elevation, and the human clicks it.

## Commands
| Goal | Run |
|---|---|
| Show what this machine can do, before anything installs | `SETUP report run --phase pre` |
| Provision in the background (report first, then installs) | `SETUP run --detach [--with nightly,capture,ctx,...]` (also installs the Playwright CLI when Node.js is there) |
| Poll it (returns early when the phase changes) | `SETUP status --json --wait 60` |
| Only plan (installs nothing) | `SETUP plan`, then read `<workbench home>/state/plan.md` |
| After the WSL reboot (normally automatic at sign-in) | `SETUP resume` |
| Which tools are behind their tested version (changes nothing) | `SETUP update --check`, then read `<workbench home>/state/update.md` |
| Move the tools setup installed to the tested versions | `SETUP update` (`--with update-latest`: the newest instead); a run does it after verify unless `--no-update` |
| Health check (exit 0 ok, 1 warnings, 2 errors) | `SETUP doctor` (`--bundle support.zip` for IT: redacted); rows `updates` and `claude startup warnings` included |
| Backup / restore drill | `SETUP backup`, then `SETUP restore <zip> --to <empty folder>` |
| Undo machine changes (task, RunOnce, env vars, Git key, PATH shim) | `SETUP undo-config`, then `--apply` |
| Per-client profile | `PROFILE create <name>` · `PROFILE list` · `PROFILE launch <name>` · `PROFILE remove <name>` |

## How to drive a run
1. Run the report and show the user its summary before anything else.
2. `SETUP run --detach`, then poll `SETUP status --json --wait 60` until `running` is false. Tell the user the
   phase in one short line each time; do not narrate every poll.
3. Read `exit_code`: 0 done · 3 done with ask-IT items · 4 a step failed · 5 waiting on a human (reboot) · 2 setup
   was already running or the environment is wrong.
4. For every `ask_it` entry, show its draft text so the user can send it to IT. For every `failed` entry, show the
   one-line error; do not work around it.
5. Finish with `next` from the state (often "Onboard" below).

## Never
- Run `SETUP run` in the foreground from a session: it can take an hour; always `--detach` and poll.
- Turn on an opt-in (`--with`) the user did not ask for.
- Update a tool IT or the user installed: `update` lists it as it-managed and leaves it. A tool in use (git, PowerShell,
  Node.js, Claude Code) is deferred: show the user the command from `update.md`, never close their programs. `claude update`
  stays the user's choice. A denied update is an ask-IT item: quote it, do not retry.
- Put `CLAUDE_CONFIG_DIR`, a git repository or the knowledge index inside OneDrive (doctor fails on each).

## Onboard: fill in USER.md
Goal: a filled-in `<claude config dir>/workbench/USER.md` (imported into every session) and a few seed
lines in the knowledge base's `_shared/HOT.md`, in about five minutes.

### Rules for the interview
- **Work facts only.** Never ask for passwords, tokens, keys, one-time codes, home address, family,
  health, ID numbers or anything about the user's life outside work. If the user volunteers one, do
  not write it down, and say so.
- Ask in three short rounds, not one long form. Offer an example answer for each question; accept
  "skip" for anything. Do not guess an answer the user did not give.

### Round 1: who and when
1. What should I call you?
2. Your role and team?
3. Time zone and usual working hours?
4. Where do your organisation's rules for AI tools live (a link or a page name)?

### Round 2: how you work and write
5. How do you sign off, greet and sound in email and chat? Any phrases you never use?
6. Anything about how you like to work that differs from the kit's working style (answer length,
   what to ask before doing)?

### Round 3: repos, norms and limits
7. Which repos and tools do you use most (repos, languages, editor, ticketing, chat, CI)?
8. Review and merge norms: PR size, required approvals, who merges, branch naming, commit style?
9. What must I never do here (for example: push to main, comment on other teams' PRs, touch
   production, email customers)?

### Write it
Put the answers in a JSON file in your scratch folder (keys in the docstring of
`scripts/onboard.py`; lists for repos, tools, review norms, never-do items, work preferences and
facts), then preview and write:
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/onboard.py" --answers answers.json --dry-run
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/onboard.py" --answers answers.json
```
Show the user the preview before the real write. The script refuses credential-shaped answers,
copies the old USER.md to `workbench/backups/onboard-<stamp>/`, and replaces its own block in
`_shared/HOT.md` on a re-run. Delete the answers file afterwards.

### Then
- Tell the user USER.md loads at the next session start (or after `/clear`).
