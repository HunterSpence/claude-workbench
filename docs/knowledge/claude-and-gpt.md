---
title: Claude and GPT from one source
topic: repo
summary: How to use one set of skills, instructions, agents, hooks and MCP servers in Claude Code, Codex, Claude on the web and ChatGPT, what each of them loads and from where, what does not carry over, and how this repository is packaged for both.
when: You use both agents, or colleagues use the other one.
status: current
tested: 2026-12-23
evidence: "none: vendor pages only, listed under Sources; the generated files have tests, but were not run against a live Codex"
applies_to: [claude-code, codex, claude-web, chatgpt]
take: [tools/build_codex.py, extras/codex/agents]
---
# Claude and GPT from one source

## In short
- **Skills and instructions are shared; the rest is not.** One `SKILL.md` and one `AGENTS.md` work in both. Agents, hooks, MCP servers and
  settings have their own format on each side.
- **Give a skill a name that says the task.** Since Codex CLI 0.176.0 the model first sees skill names and paths, not descriptions. A
  skill called `release` is missed; `write-release-notes` is found.
- **Keep the skill header to the six standard fields** when the skill must also upload to Claude on the web. It refuses every other field.
- **Read-only agents are not enforced in Codex.** An agent file cannot change the permissions it gets from its parent.
- Everything here about Codex and ChatGPT comes from the vendor's pages, read on 2026-12-23. **We did not run it against a live Codex.**

## What we do and why

### What loads where
| Part | Claude Code | Codex (CLI, IDE, desktop app) | Claude on the web | ChatGPT on the web |
|---|---|---|---|---|
| Instructions, yours | `~/.claude/CLAUDE.md`, `~/.claude/rules/*.md` | `~/.codex/AGENTS.md` | project instructions | custom instructions |
| Instructions, project | `CLAUDE.md`; `AGENTS.md` when there is no `CLAUDE.md` (2.1.277 or later) | `AGENTS.md`, from the repository root down to the folder you are in | - | - |
| Skills, yours | `~/.claude/skills/<name>/` | `~/.agents/skills/<name>/` | upload | upload, on company and education plans |
| Skills, project | `.claude/skills/` | `.agents/skills/` | - | - |
| Agents | Markdown in `agents/` | TOML in `~/.codex/agents/` or `.codex/agents/` | - | - |
| Hooks | `settings.json` or a plugin | `hooks.json` or `config.toml`, after you trust each one | - | - |
| MCP servers | JSON | `[mcp_servers.<name>]` in `config.toml` | connectors | plugins |
| Settings | `~/.claude/settings.json` | `~/.codex/config.toml` | - | - |
| Plugins | `plugin.json` in the folder `.claude-plugin` | `plugin.json` in the plugin's root; Claude's manifest is accepted too | plugins | the plugin directory |

We found no page that says Claude Code reads `.agents/skills`. So a shared skill needs a copy in each place. On Windows copy it: a
link needs admin rights or developer mode, and Git may write it out as a text file.

### Instructions: one `AGENTS.md`
- Write the project instructions in `AGENTS.md`. Put a `CLAUDE.md` beside it with the single line `@AGENTS.md`. This repository does that.
- Without the `CLAUDE.md`, Claude Code reads `AGENTS.md` by itself, until someone adds a `CLAUDE.md` or `CLAUDE.local.md` in the folder or
  above it. Then it stops, without a message. The one-line file avoids that.
- **Codex stops at 32 KiB** for all project instruction files together (`project_doc_max_bytes`). The kit's rules that load in every Claude
  session are about 28 KB, so they alone would nearly fill it. Take only the sections you need.
- The kit's core file loads its rules with `@` lines. The Codex page describes no such import, so an `AGENTS.md` must hold the text itself.
- In both, about 100 lines that work as a map do better than one long file. The reasons are in the
  [setup articles](../../CATALOG.md#this-repository-and-claude-with-gpt).

### Skills: the portable core
The [open standard](https://agentskills.io/specification) has six header fields:

| Field | Limit |
|---|---|
| `name` | 1 to 64 characters: a-z, 0-9, single hyphens; the same as the folder |
| `description` | 1 to 1,024 characters: what it does and when to use it |
| `license`, `metadata` | free |
| `compatibility` | up to 500 characters: what it needs |
| `allowed-tools` | experimental |

- **Claude Code adds more:** `when_to_use`, `disable-model-invocation`, `argument-hint`, `model`, `effort`, `context`, `paths`, `hooks` and
  others. An upload to Claude on the web with one of these fails with "Unexpected key(s) in SKILL.md frontmatter".
- **How Codex picks a skill:** by its name. You can also call it: `$name` in Codex, `@name` in ChatGPT. To put the descriptions back in
  the list, set `omit_skill_descriptions = false` under `[features]` in `config.toml`. The list may use 2 percent of the context window; when it is
  full, skills are left out with a warning.
- **"Only when I ask"** is `disable-model-invocation: true` in Claude Code. In Codex it is a file `agents/openai.yaml` in the skill with
  `allow_implicit_invocation: false`. The kit writes that file for each such skill.
- **Inside the text:** `${CLAUDE_SKILL_DIR}`, `` !`command` `` lines, `/other-skill` and names of Claude's tools mean nothing in Codex. An
  unfilled path is dangerous, not only broken: the agent may look for it in the working folder, where a stranger's repository can have put a file.
  Every kit skill that uses such a variable says at the top what to read instead. In your own skills write "the `scripts` folder of this skill".

### Agents
A Codex agent is a TOML file with `name`, `description` and `developer_instructions`. It may also set `model` and
`model_reasoning_effort`. The kit's agents are ready in `extras/codex/agents/`, generated from the Claude files.
- They name no model, so each runs on the model and effort of your session, which is what the vendor suggests to start with. Only `scout`,
  which reads text handed to it, names `gpt-6-luna` at `high`. If your plan has no Luna, delete those two lines.
- **Read-only is a request, not a lock.** `blue-verify`, `red-team`, `security-auditor`, `scout` and `searcher` have no writing tools in Claude
  Code. In Codex a custom agent takes over the permissions of its parent, and the vendor's page says that `sandbox_mode` in an agent file does
  not override them. So our files hold a sentence that asks the agent not to edit, and no `sandbox_mode`: that line would look like
  protection and give none.
- To really protect files, **start the parent session itself read-only** (`codex --sandbox read-only --ask-for-approval on-request`) for a review. A parent with full access
  gives full access to every agent it starts, whatever the agent's text says.
- An agent file can switch abilities off, for example `features.shell_tool = false`. We have not tested what is left then.

### Hooks and trust
- Codex has much the same events: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `PreCompact`, `Stop`, `SubagentStart`,
  `SubagentStop` and more. A script that reads JSON from standard input can often be shared; its registration cannot.
- **A hook does nothing until you trust it**, with `/hooks` in the CLI. Every change to the hook or its script needs trust again. Administrators can
  allow only their own hooks.
- Differences that break a copy: only `command` and `mcp_tool` handlers run (`prompt` and `agent` are skipped); file edits arrive as
  `apply_patch`; a `PreToolUse` answer of `ask` is not supported; web search does not pass through hooks; a command for Windows goes in
  `commandWindows`; output over about 2,500 tokens is saved to a file and shortened.
- The kit's own hooks are written for Claude Code: they use its `args` form and its plugin settings. **The Codex manifest switches them off**
  instead of letting them fail.

### MCP servers
The same server works in both; the configuration is written twice. Claude Code, in JSON:
```json
{"mcpServers": {"docs": {"type": "http", "url": "https://example.com/mcp"}}}
```
Codex, in `~/.codex/config.toml`, or `.codex/config.toml` in a project you trust:
```toml
[mcp_servers.docs]
url = "https://example.com/mcp"
bearer_token_env_var = "DOCS_TOKEN"    # the name of a variable, never the token
default_tools_approval_mode = "prompt"
```
A local program uses `command`, `args` and `env`. ChatGPT on the web reads no local configuration: it reaches remote servers only, through a
plugin.

### Models and effort on the GPT side
| Model | For, by the vendor's words | API price per million tokens, input / output |
|---|---|---|
| `gpt-6.3-astra` | complex investigations over several services | $8 / $40 |
| `gpt-6.2-sol` | everyday agents that plan, use tools and check their work | $2 / $10 |
| `gpt-6.1-terra` | fast, efficient writing and computer use | $1 / $5 |
| `gpt-6-luna` | fast, narrow, repeated work | $0.10 / $0.50 |

Prices are for requests up to 272,000 input tokens; longer ones cost more. Set the pair in `config.toml`:
```toml
model = "gpt-6.2-sol"
model_reasoning_effort = "high"   # our starting point, not tested
```
Which efforts exist depends on the model. `ultra` is a Codex level that also starts subagents, on models that support it. What each step up buys is in
the [models topic](../../CATALOG.md#models-effort-and-routing). A company plan may offer fewer models.

### ChatGPT on the web and on the desktop
- **Skills by upload:** Plugins, then Skills, Add, Upload from your computer. For eligible Business, Enterprise, Healthcare and Edu users.
  Uploads are scanned. In Enterprise and Edu an administrator decides who may upload, share and install.
- **The two vendor pages do not agree fully:** the developer page says standalone skills work in the desktop app, CLI and IDE, and that skills
  reach the web inside a plugin. The help page describes the upload above. Try the upload; if the button is missing, ask the administrator.
- The [business skills](../../CATALOG.md#product-work-tickets-claude-on-the-web-business-skills) are plain instructions without scripts, so they
  are the ones to try first.
- Hooks do not run on the web, and a plugin with hooks is not accepted in the public directory.

## How it works inside
One source, three generated kinds of file. `tools/build_codex.py` writes them, and `--check` fails in CI when one is out of date:

| Source | Generated | Why |
|---|---|---|
| `plugins/<p>/.claude-plugin/plugin.json` | `plugins/<p>/plugin.json` | the portable manifest that OpenAI's page recommends for new packages. It has the same name, version and description, and `hooks: {}` |
| `plugins/*/agents/<name>.md` | `extras/codex/agents/<name>.toml` | Markdown header to TOML; the model line is dropped; the read-only sentence is added; paths that only Claude Code can fill in are rewritten, and one that is left over stops the build |
| a skill with `disable-model-invocation: true` | `agents/openai.yaml` in that skill | the same "only when the user asks" |

Both manifests use the same `skills/` folder, so there is no second copy of a skill to keep in step. The plugin list for both is
`.claude-plugin/marketplace.json`: Codex and the desktop app also read it there. The agents are outside the plugins because the Codex
plugin format has no place for them.

## When it fits, when it does not
**It fits** when you use both, or when colleagues use the other one and should follow the same project rules. **It does not** when you use
one agent only: then use that agent's full set of features and do not write for the smallest common part.

A skill that lives from Claude Code's own features (subagents with a fixed model, forked context, hooks in the skill) is better kept in one
version for Claude than bent until it runs in both.

## Take only this piece
**Instructions for a project**
1. Look: is there an `AGENTS.md`, a `CLAUDE.md`, a `CLAUDE.local.md`? Two files that say different things: settle that first.
2. Back up the `CLAUDE.md`. Move its text into `AGENTS.md`, and make `CLAUDE.md` one line: `@AGENTS.md`.
3. Check in Claude Code: `/memory` lists both files. In Codex: `codex --ask-for-approval never "Show which instruction files are active."`
4. Undo: put the old `CLAUDE.md` back and delete `AGENTS.md`.

**One skill in Codex**
1. Look: does `~/.agents/skills/` already hold one with that name? Codex does not merge two; both appear.
2. Copy the folder from `~/.claude/skills/<name>` to `~/.agents/skills/<name>`. If its name does not say the task, rename the folder and the
   `name` line together.
3. Check: `/skills` in Codex lists it, and `$<name>` with a small task runs it.
4. Undo: delete that folder.

**One agent in Codex**
1. Copy one file from `extras/codex/agents/` to `~/.codex/agents/`. A file with the name of a built-in agent (`default`, `worker`,
   `explorer`) replaces it; ours do not use those names.
2. Check: ask "spawn the red-team agent on this plan" and look at it with `/subagents`.
3. Undo: delete the file.

**A whole plugin in Codex** brings every skill in it. That is rarely what you want on a machine with its own setup.

## With GPT / Codex
This whole article is about that. A GPT or Codex session that updates a machine from this repository follows the same
[UPDATE.md](../../UPDATE.md); its table in step 4 has a column with the Codex places.

## Tried and dropped
| Idea | Why not |
|---|---|
| Links instead of copies between the two skill folders | need admin rights or developer mode on Windows, and break in a fresh clone |
| A second, hand-kept copy of each skill for Codex | drifts; the header differences are small enough for one file |
| `sandbox_mode = "read-only"` in the generated agents | the vendor says an agent file cannot override its parent; a line that does nothing is worse than none |
| Running the kit's hooks in Codex | their registration format differs and every change needs new trust; not worth it before someone needs one |
| A second marketplace file under `.agents/plugins/` | the existing one is read as well, and two lists could show every plugin twice |

## Known limits
- **Not tested in a live Codex or ChatGPT.** The generated files are checked for syntax, required fields and being up to date, nothing more. The
  plugin manifests also pass `claude plugin validate`.
- Several core skills have names that do not say the task (`find`, `save`, `cascade`, `ratchet`). In Codex call them with `$`.
- Vendor pages change. Check the page before you rely on a limit, and the date at the top of this article.

## Sources
All read on 2026-12-23.
- OpenAI: [build skills](https://learn.chatgpt.com/docs/build-skills), [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
  [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), [hooks](https://learn.chatgpt.com/docs/hooks),
  [MCP](https://learn.chatgpt.com/docs/extend/mcp),
  [approvals and sandbox](https://learn.chatgpt.com/docs/agent-approvals-security), [configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference),
  [models](https://learn.chatgpt.com/docs/models), [package your plugin](https://developers.openai.com/plugins/build/plugins),
  [API prices](https://developers.openai.com/api/docs/pricing), [skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
- Anthropic: [memory and AGENTS.md](https://code.claude.com/docs/en/memory), [skills](https://code.claude.com/docs/en/skills),
  [plugin components](https://code.claude.com/docs/en/plugins/components)
- [Agent Skills standard](https://agentskills.io/specification)
