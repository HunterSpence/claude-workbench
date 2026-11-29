---
name: infrastructure
description: "Upkeep of this machine's Claude Code stack (versions, plugins, skills, agents, hooks, settings, MCP, KB, token use), NOT servers or cloud infrastructure. Use for 'is our setup current', 'audit the stack', 'what changed in Claude Code', 'upgrade <item>'. Modes: status, audit, deep, upgrade."
when_to_use: "Load before changing Claude Code settings, plugins, skills or MCP servers here."
---
# /infrastructure: keep this machine's Claude Code stack current, lean and safe

**The term.** "Our infrastructure" or "the stack" means the Claude Code agent stack on this laptop: Claude Code itself,
the workbench kit and its plugins, your own skills and agents, settings and hooks, MCP servers, the knowledge base and
its index, and the token economy. It never means servers, cloud accounts or the company's infrastructure; for those this
skill does nothing.

## Never (read first)
- **Never run the kit's updater, installer or setup here**: not `kit_update.py`, `install.py` or `setup.py` (its `doctor`
  and `update --check` included), and not the `kit-update` or `setup` skills. This machine keeps custom settings. Kit
  changes arrive as `UPDATE.md` sections; anything else is a hand edit with a backup and an undo (upgrade, step 6).
- **A company-policy block is a stop.** A hook, permission or managed-settings denial, a proxy 403 or 407, a blocked host
  or a declined UAC prompt: quote the message word for word, write the IT ask (`<KIT>/docs/admin-asks.md`, guide
  `<KIT>/docs/howto/39-when-a-policy-blocks-you.md`) and stop. Never retry by another route, tool or shell.
- **Install, upgrade or enable nothing outside the upgrade gate.** A plugin, skill or MCP server is code that runs with
  your rights.
- **Never print a credential value**, `.claude.json` or an environment value: name the setting and stop.
- **GitHub is anonymous HTTPS reads only** on this machine: no sign-in, no push, no issues or comments.
- **`claude update` only when the user asks in their own message**; IT may pin the version.
- **An `UPDATE.md` section the user names is its own gate:** follow it as written; this skill's upgrade steps do not
  apply to it.

## Where things are
`<CH>` = `%USERPROFILE%\.claude` · `<WB>` = `<CH>\workbench` · `<KIT>` = `<WB>\kit` · `<KB>` = `kb_root` in
`<WB>\config.json` · Python = `py -3`.
- **Decision note** (one home for the snapshot, the open list and every decision): `<KB>/ai/claude-code-stack.md`.
  Create it from the template at the end the first time.
- **Findings behind the checks:** `<KB>/_shared/digests/claude-code-stack-upkeep.md`. Kit facts it links, never repeats:
  `<KIT>/docs/token-diet.md`, `<KIT>/docs/models.md`, `<KIT>/docs/model-routing.md`, `<KIT>/settings/SETTINGS.md`,
  `<KIT>/docs/known-limits.md`.

## Design rule: token savings at full performance
Cut tokens only where quality cannot drop:
- the prompt-cache lifetime, set per measured need;
- tool schemas a persona never uses (`disallowedTools`);
- saying what to keep at compaction (`/compact <what to keep>`);
- deterministic checks (scripts, tests) before any model call;
- delta-only research: report what changed since the last recorded run;
- measuring before and after (`token_split.py`, `/usage`, `/context`).

Never, to save tokens: lower effort, truncate tool output, drop CLAUDE.md or rules for a subagent (`omitClaudeMd`), or
hide skills (`skillOverrides` set to `off` or `user-invocable-only`). Every finding and every upgrade states its token
effect and its quality effect.

## Evidence labels
Every reported line carries one: **VERIFIED** (ran or read it this session; name the command), **PLAUSIBLE** (follows
from verified facts), **ASSUMED** (not checked). A check that did not run is a finding, never a pass.

## status (default)
Read-only, except that it rewrites the decision note's `## Snapshot` block at the end. Give each command an explicit timeout; run them from the folder where Claude Code normally starts.
```
claude --version
claude plugin list
node -v ; git --version ; py -3 --version
py -3 <KIT>/tools/mcp-healer/mcp_healer.py check
py -3 <KIT>/plugins/workbench-kb/scripts/kb_health.py
py -3 <KIT>/plugins/workbench-core/skills/find/scripts/doc_index.py status
py -3 <KIT>/plugins/workbench-core/skills/brain-audit/scripts/audit.py --surface --json --project "$PWD"
py -3 <KIT>/tools/token-split/token_split.py --days 14
```
In the session: `/mcp` (connected servers), `/usage` (plan usage and the `Prompt cache (main)` line), `/context` (what
fills the window). `token_split.py` reads usage fields only, never message text.

Report **failures first**, one line each:
- a version or plugin that changed since the decision note's `## Snapshot`, or a plugin you did not add;
- an MCP server DOWN or DEGRADED (with the healer's reason);
- a `kb_health.py` FAIL (verbatim), or the find index keyword-only with its `mode_reason`;
- the instruction surface over its cap (`audit.py` exit 1);
- a token shift: the subagent share, cache writes or the biggest sink moved since the last snapshot.

Then one line: `STATUS claude=<ver> plugins=<n> mcp=<ok>/<total> kb=<pass|fail> index=<hybrid|keyword> surface=<bytes>
top-sink=<category>`, and replace the decision note's `## Snapshot` block with today's values (the save skill's journal
keeps the history).

## audit
No installs and no edits. Run status, then:
- `/workbench-core:brain-audit`: the instruction surface, settings, hooks and skill routes, ranked.
- `/workbench-core:skill-scan` over your skills and the plugin cache. Its static pass makes no network calls; `--llm-top`
  sends skill text to a model provider, so use it only where that is allowed.
- The digest's checks, each a read: a bucket-level `subagentPromptCacheTtl` that overrides a persona's own
  `experimental.cacheTtl`; tools each custom persona carries but never uses; skill descriptions starved by the listing
  budget (`/doctor`, `claude --debug`); hooks that fail open where they enforce a policy.
- Once, if the user agrees (two real model calls): `py -3 <KIT>/tools/token-split/token_split.py startup`.

Output one ranked table, best to worst, no padding rows:

| Rank | Finding | Label | Token effect | Quality effect | Fix | Cost | IT ask? |
|---|---|---|---|---|---|---|---|

Each row becomes or updates a line under `## Open` in the decision note. Fixes are not applied here: "say
`upgrade <item>`".

## deep
A periodic research pass on what changed in Claude Code and around it: monthly, or when the user asks "what changed".
1. **Delta-only frame.** Read the decision note's `## Deep runs` for the last run's date and findings; put today's date
   and the installed versions (status) in the frame. Ask only what changed since.
2. **Run `/workbench-core:deep-research`** with these lanes, one `researcher` each, launched in one message:
   - Claude Code: changelog and the settings, hooks, sub-agents, skills, prompt-caching and costs pages;
   - models: prices, deprecations and effort guidance, against `<KIT>/docs/models.md`;
   - advisories for every installed component (OSV, GitHub advisories, the projects' security pages);
   - the plugins, skills and MCP servers in use: new versions, renames, deprecations;
   - token and context practice: vendor engineering posts, and third-party measurements only when someone reproduced
     them.
   A narrower question: the `research` skill at the tier the user names (medium by default).
3. **Concurrency.** Parallel lanes are capped per session by `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` (the kit's profiles
   lower it; `<KIT>/settings/SETTINGS.md`) and inside one Workflow run by `CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS`
   (vendor defaults in the digest). Keep the lane count within the session cap and do not raise either cap on this
   laptop. A usage-limit error means stop launching.
4. **Web access follows company policy.** A blocked host is a finding for the report (and an IT ask if a lane needs it),
   never a reason to route around it.
5. **Output:** the deep-research decision list (critical / yes / maybe / no). Each item names its token effect, its
   quality effect and its gate (none, `upgrade`, or IT). Add a dated line to `## Deep runs` with the critical and yes
   items. A report for other people goes where the user says.

## upgrade <item>
One item at a time, only when the user names it. Stop at the first red and report it.
0. **Pre-flight.** Name the item, the installed and target versions, the exact source (the vendor's own repository,
   marketplace or registry; never a fork, a mirror or a search result) and every file it touches. If company policy
   governs it (managed settings, a marketplace, MCP or model allow-list, an IT-pinned Claude Code), stop and draft the
   ask from `<KIT>/docs/admin-asks.md`.
1. **Advisories clean** for the exact target version, on OSV and GitHub advisories (anonymous):
   ```
   curl -s https://api.osv.dev/v1/query -d '{"version":"<ver>","package":{"name":"<pkg>","ecosystem":"npm"}}'
   curl -s "https://api.github.com/advisories?affects=<pkg>@<ver>&ecosystem=npm"
   ```
   (Python packages: ecosystem `PyPI` on OSV, `pip` on GitHub.) `{}` from OSV and `[]` from GitHub mean nothing known.
   A git-only plugin or skill has no package: read its repository's security advisories page instead.
2. **Release at least 3 days old** (date from the registry, the release page or the changelog), unless the target is the
   fix for a published advisory that affects the installed version.
3. **Scan code before it runs.** A skill or plugin, new or changed: `skill-scan` with `--skills-dir <unpacked copy>`, and
   ask the user to run `/workbench-core:plugin-review <path>` for third-party code. A HIGH or CRITICAL finding in a
   high-signal category stops the upgrade. An MCP server: read its command, pin an exact version (never `@latest`) and
   name where its data goes (`<KB>/_shared/digests/mcp.md`).
4. **Isolated trial.** Unpack into a scratch folder outside `<CH>` and the KB. A plugin: `claude --plugin-dir <folder>`
   in a throwaway project. A skill: copy it into a scratch project's `.claude/skills/` and start a session there. An MCP
   server: add it at project scope in a scratch folder. Claude Code itself: after the gate, the user runs the update, or
   it is an IT ask. A policy that blocks the trial is a stop.
5. **Check.** The item's own test; for a skill, a trigger probe (`<KIT>/tools/skill-probe/skill_probe.py`, guide
   `<KIT>/docs/howto/51-check-that-skills-fire-and-rules-hold.md`); status again; `/workbench-core:brain-audit`. Settings,
   hooks and agents load at session start, so check them in a new session. When the change alters what loads at startup,
   run `token_split.py startup` before and after (ask first).
6. **Backup and undo, then apply.** Copy every file it will touch to `<file>.bak-<item>` beside it (a folder: copy it
   whole beside itself). Write the undo as exact commands into the decision note first: restore the copies, `claude
   plugin disable <name>` or `uninstall`, `claude mcp remove <name>`. Then apply by hand (Edit, or the vendor's own
   install command), never through the kit's installer.
7. **Record.** One line under `## Decisions` in the decision note:
   `- <YYYY-MM-DD> <item> <from> -> <to>: adopted | rejected | deferred | watch · advisories <clean or ids> · age <n> d ·
   scan <result> · token <effect> · quality <effect> · undo <how> · <label>`.
   A fact that changed keeps its old line, marked `SUPERSEDED (<date>): was X, now Y`. Add a journal line through the
   save skill, and tell the user to restart every Claude Code window when settings, hooks, agents, plugins or MCP
   configuration changed.

## Decision note template (`<KB>/ai/claude-code-stack.md`)
```
---
title: Claude Code stack on this machine
domain: ai
tags: [claude-code, upkeep]
status: active
---
# Claude Code stack on this machine
Owned by the infrastructure skill. Findings: `_shared/digests/claude-code-stack-upkeep.md`.
## Snapshot
## Open
## Decisions
## Deep runs
```
