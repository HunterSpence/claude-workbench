# workbench-core

The main plugin of claude-workbench: agent personas, workflow skills and the stdlib-only hooks. The installer registers it from the local kit copy; invoke a skill as `/workbench-core:<skill>`. Claude also
picks a skill on its own when the task matches its description, except the user-invoked ones marked below.

## Agents (`agents/`)
| Agent | Model, effort | For |
|---|---|---|
| `flagship` | opus, high | hard or irreversible build, regulated work, final documents |
| `blue-verify` | opus, high | the final gate, read-only |
| `security-auditor` | opus, high | security review, read-only |
| `researcher` | opus, high | the research report |
| `ops-runner` | opus, high | work on a server |
| `searcher` | opus, low | one web question; does not load your rules files, carries its own |
| `implementer` | sonnet, high | one planned slice with its test |
| `breadth` | sonnet, high | collecting from files, logs, sites |
| `red-team` | sonnet, high | attack, never patch |
| `green-team` | sonnet, high | an independent alternative |
| `scout` | haiku, high | read and extract text you hand it |
| `sonnet-max` | sonnet, max | only when you ask for it |

`opus` and `sonnet` are aliases: Claude Code gives each the newest version your organisation allows
(`settings/SETTINGS.md`, "Models"). Which persona fits which task is in `docs/model-routing.md` at the kit root. Workers
that never use a skill have the Skill tool off, which drops the skill list from every request they make.

## Skills (`skills/`)
| Group | Skills |
|---|---|
| Building and fixing | `cascade`, `ratchet`, `repo-fix`, `repo-review`, `spawn`, `handoff`, `ponytail` |
| Research and knowledge | `research`, `find` |
| Office and output | `office-docx`, `office-pptx`, `office-xlsx`, `office-render`, `pdf-report`, `diagram`, `ui-build` |
| Plugins and MCP | `skill-scan` |
| Setup and health | `setup-audit`, `kit-update`, `build-github-repo`, `github` |
| User-invoked only (Claude suggests them, never starts them) | `setup`, `cleanup`, `laptop-audit`, `vdi-drive`, and the authoring and admin skills `plugin-factory`, `plugin-review`, `web-packager`, `mcp-builder`, `app-navigator`, `mcp-heal`, `brand-spec` |

## Hooks (`hooks/hooks.json`, scripts in `scripts/`)
Every hook fails open (an error prints nothing) and has a time limit. None of the wired hooks blocks a shell command;
permission rules carry that (`settings/SETTINGS.md`). `/hooks` in Claude Code lists what is registered.

Cost per call is the median wall time of one run on one Windows 11 laptop (Python 3.13, 7 to 15 runs; a bare
`python -S` start is about 13 ms of it). Expect other numbers with antivirus scanning. Tokens are only spent when a hook
adds text.

| Script | When | Time limit | Cost per call | What it adds |
|---|---|---|---|---|
| `session_start.py` | session start | 15 s | 40 ms | the model pins, memory state, due items |
| `ponytail_auto.py` | each Read or edit (the first code one per context injects) | 10 s | 35 ms; the injecting call about 120 ms with the map | the ponytail rules (about 2,900 characters) and a codebase map (up to 2,000), once per context |
| `ponytail_auto.py` | each prompt; after compaction; start of `flagship` or `implementer` | 10 s | 35 ms; 120 ms with the map | build-intent prompts inject as above; the two builders get the map only |
| `auto_invoke.py` | each prompt | 10 s | 40 ms | a one-line skill hint |
| `read_flood.py` | before each Read | 10 s | 35 ms | denies a Read that would fail or flood the context; `allow_large: true` passes the size checks |
| `checkpoint.py` | after each edit | 30 s | 35 ms | a journal reminder now and then |
| `bug_hint.py` | after a failed tool call | 10 s | 40 ms | one line naming a known-failure card |
| `precompact.py` | before compaction | 15 s | 35 ms | nothing; marks that a save is due |
| `cred_check.py` | end of each turn | 15 s | 30 ms | blocks once if the reply holds a credential-shaped value |
| `config_change_log.py` | a settings file changes | 5 s | 30 ms | nothing; writes a log line |
| `instructions_loaded.py` | an instruction file loads (background) | 10 s | no wait | nothing; writes a log line |

**Ponytail hook.** The map needs `node` (without it you get the rules only; `PONYTAIL_MAP=0` turns it off). It reads
names from your source files and runs `git ls-files` with the repository's `core.fsmonitor` command disabled. If the
stock ponytail plugin is enabled in your settings, the hook adds no second copy of the rules; the two builders still get
the map. Not seen: a plugin loaded with `--plugin-dir`. Why the first Read and not the first edit: in our bench a
write-only trigger kept 4 to 15 percent of the saving, adding Read 34 to 38 percent (5.5 models).

### Two opt-in hooks (off until you add them)
Add either to `~/.claude/settings.json`. `<python>` is your interpreter; the path is the installed kit copy.

- **`finish_check.py`** (about 35 ms per turn end): when the reply hands you a list of work Claude could still do, it blocks
  the stop once and says to do it. Waiting on agents and asking before an outward or paid step pass.

```json
"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "<python>",
  "args": ["-S", "<claude config dir>/workbench/kit/plugins/workbench-core/scripts/finish_check.py"], "timeout": 10}]}]}
```

- **`usage_brake.py`** (about 30 ms on **every** tool call): at 98 percent of a weekly, 5-hour or spend window subagents
  end and the session is told to save; at 99 percent only saving calls run. It reads what the kit's statusline saved from
  Claude Code's `rate_limits`, which the vendor sends for Pro and Max subscribers and behind a gateway with a spend limit:
  **on a Team or Enterprise seat without one it does nothing.** Threshold: `env.WORKBENCH_BRAKE_PCT`. Off for a while:
  write an epoch time into `<claude config dir>/workbench/state/usage-brake-off`.

```json
"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "<python>",
  "args": ["-S", "<claude config dir>/workbench/kit/plugins/workbench-core/scripts/usage_brake.py"], "timeout": 10}]}]}
```

## Configuration
One option, `python`: the interpreter that runs the hooks. The installer fills in the one it detected; avoid the
Microsoft Store stub on Windows. Skills that need packages list them in their own `requirements.txt`.

## Licence
MIT, like the rest of the kit. Adapted or copied from other projects, each with its notice: the `ponytail` skill and the
rules inside `flagship` and `implementer`, and `scripts/vendor/ponytail-map.js` (DietrichGebert/ponytail, MIT); see `THIRD-PARTY.md` at the kit root.
