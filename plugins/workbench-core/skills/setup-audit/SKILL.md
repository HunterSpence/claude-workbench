---
name: setup-audit
description: "Audit this machine's Claude Code setup (is it current, audit the setup, instructions ignored, upgrade a plugin or skill): versions, hooks, instruction files, skills, MCP, knowledge base, tokens. Reports first; not servers or cloud."
license: MIT
compatibility: One laptop, no server needed. Python 3.10 or newer; the workbench kit tools are used when present.
when_to_use: "ALWAYS load when instructions, hooks or the KB seem stale, ignored or contradictory."
---

# setup-audit: keep this machine's Claude Code setup current, lean and safe

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

> Python: `${user_config.python}` is the interpreter chosen when the plugin was installed. If it
> appears unreplaced (the skill was copied in without the plugin), use `py -3` on Windows and
> `python3` on Linux, macOS and WSL, never the Microsoft Store `python` stub.

The setup means Claude Code itself, plugins, your own skills and agents, settings and hooks, MCP servers, instruction
files, the knowledge base and token use. It never means servers, cloud accounts or a company's infrastructure.

| Mode | When | Changes anything? |
|---|---|---|
| `status` (default) | "is my setup in order?" | only its own snapshot note |
| `audit` | "audit the setup", something is ignored or contradictory | no |
| `deep` | "what changed since last time?" | no |
| `upgrade <item>` | the user names one item | yes, with a backup and an undo |

## Never
- Never run the kit's installer or updater (`install.py`, `setup.py`, `kit_update.py`) from here: this machine may keep its
  own choices. Kit changes are taken from `UPDATE.md` or by hand.
- **A policy block is a stop.** A permission or managed-settings denial, a proxy 403 or 407, a blocked host or a declined
  elevation prompt: quote the message word for word, draft the request to IT, stop. Never retry by another route.
- Never install, upgrade or enable anything outside `upgrade`. A plugin, skill or MCP server is code with your rights.
- Never print a credential value, `.claude.json` or an environment value: name the setting and stop.
- `claude update` only when the user asks; IT may pin the version.

`<KIT>` below is the kit folder (`<Claude config dir>/workbench/kit`, or a clone of the kit repository). A tool that is not
there or a command that fails is a finding ("not run"), never a pass.

## status
Run these as parallel calls, each with a timeout:
```
claude --version
claude plugin list
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/audit.py" --surface --json
"${user_config.python}" <KIT>/tools/mcp-healer/mcp_healer.py check
"${user_config.python}" <KIT>/plugins/workbench-kb/scripts/kb_health.py
"${user_config.python}" <KIT>/tools/token-split/token_split.py --days 14
```
In the session: `/mcp`, `/usage`, `/context`. To hold versions and checks to what you want, `<KIT>/docs/knowledge/assets/stack_status.py`
reads one `stack.json` and prints the red lines only (example file beside it).

Report failures first, one line each: a version or plugin that changed since the last snapshot, an MCP server down, a
`kb_health.py` FAIL, the surface check exiting 1, a model pin older than the newest model this seat may use, a jump in token
use. Then replace the `## Snapshot` block of the decision note (`<knowledge base>/ai/claude-code-setup.md`, sections
`Snapshot`, `Open`, `Decisions`; create it the first time).

## audit
No installs, no edits.
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/audit.py"
```
It audits your own config folder. Add `--project <folder>` only when the user names a project.
`--json` for machine output, `--max-kb N` for the always-loaded warning (default 40), `--home DIR` for another config folder,
`--surface` for the instruction files only. Exit 1 means a CRITICAL or HIGH finding (with `--surface`: any finding).

| It checks | Why |
|---|---|
| Archive folders under `agents/`, `rules/`, `commands/`, `skills/` | scanned recursively: an "archived" persona or rule is still loaded |
| `*.bak*` next to live files | a backup of `settings.json` or `.claude.json` may hold credentials |
| Dead `@imports`, always-loaded size, a CLAUDE.md or rule over 200 lines, repeated lines | paid on every turn; long files are followed less |
| `/name` routes to missing or hidden skills | an instruction the model cannot follow |
| Hook targets that do not exist (shell and exec form) | fails on every matching event |
| Credential-looking values in settings `env` | settings get copied and shared; only the key name is printed |
| Read-only and path-scoped rules, managed settings | what else decides behaviour here |

A path that a file names is looked at only when it is a plain local path under your home, the config folder or the
project; a link or junction is not followed. The rest is listed as "not checked": asking about a network path would send
your Windows credentials to that server.

Then, what a script cannot do:
- **Contradictions:** the same fact stated two ways. Pick the owner file and link to it from the other.
- **Stale facts:** versions, model ids or host names typed into instructions. Point at whatever owns the live value.
  `<KIT>/tools/model-sweep/` finds retired model ids.
- **Skills and plugins:** `skill-scan` over your skills and the plugin cache.
- **Warnings nobody can act on:** fix the check or the rule.
- In a fresh session, `/doctor` shows load errors, and `/status` which settings apply.

Output one ranked table, worst first: severity, file, finding, fix, token effect, quality effect, needs IT? A check that
could not run gets its own MEDIUM row. End with "Fixes not applied; say `upgrade <item>` or 'fix these'."

## deep
1. Read the last run's date and findings in the decision note. Ask only what changed since.
2. Run the `research` skill's decision-list mode. Lanes: Claude Code changelog and settings, hooks, subagents, skills and
   caching pages; models, prices and deprecations; advisories for every installed component; new versions of the plugins and
   MCP servers in use; token practice that someone else reproduced.
3. Every item names its token effect, its quality effect and its gate (none, `upgrade`, IT). Add a dated line to the note.

## upgrade <item>
One item at a time. Stop at the first red and report it.
1. **Name it:** installed and target version, the vendor's own source (never a fork or a search result), every file touched.
   If policy governs it (managed settings, an allow-list, a pinned version), draft the request and stop.
2. **Advisories** clean for the exact target version (OSV and GitHub advisories).
3. **Age:** released at least 3 days ago, unless it fixes a published advisory that affects you.
4. **Scan before it runs:** `skill-scan --skills-dir <unpacked copy>` for skills and plugins; read an MCP server's command,
   pin an exact version, and name where its data goes.
5. **Trial** in a scratch folder (`claude --plugin-dir`, a scratch project's `.claude/skills/`, project-scope MCP).
6. **Back up, write the undo** as exact commands in the note, then apply by hand. Settings, hooks and agents load at session
   start: check them in a new session and tell the user to restart open windows.
7. **Record** one line in `## Decisions`: date, item, from, to, adopted or rejected, advisories, scan, token and quality
   effect, undo.

Never cut tokens in a way that costs quality: no truncated tool output, no dropped instructions for subagents. Measure
before and after.
