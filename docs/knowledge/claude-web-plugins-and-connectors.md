---
title: What works where on Claude web, desktop, Cowork, Claude Code and ChatGPT
topic: product
summary: What a skill, plugin, connector, MCP App and artifact can and cannot do on each surface, which admin switches they need, how to roll one plugin out to a company, and how to test it.
when: People should use your skills on claude.ai or the desktop app, or you roll a plugin out in a company.
status: current
tested: 2026-12-23
evidence: docs/evidence/ticket-writing-tests.md
applies_to: [claude-code, claude-web, chatgpt, codex]
take:
  - docs/knowledge/claude-web-plugins-and-connectors.md
---

# What works where on Claude web, desktop, Cowork, Claude Code and ChatGPT

## In short
- **Skills load everywhere.** Put the knowledge there, as plain instructions without scripts.
- **A connector is a remote MCP server.** On Team and Enterprise an Owner adds it once, and each member signs in.
- **An MCP App shows a page inside the chat** on Claude web, desktop and mobile. Claude Code shows only text, so each tool needs a good text answer.
- **A plugin is the box** for skills and connectors. Chat skips what it cannot run, and refuses the whole plugin if it has a top-level `bin/` folder.
- Test each surface yourself before you promise something: several features are not switched on for every organisation.

This article is mostly the vendors' own statements, opened on 2026-12-23. These products change every month: check a row before you build on it.

## What we do and why
We write one plugin of instruction-only skills (`plugins/workbench-biz`) and check it with a script against the upload rules. The same
folder then loads in chat, Cowork and Claude Code. Anything that needs a script, a hook or a local server goes into another plugin,
so that the web version never breaks.

| You want | Use | Not |
|---|---|---|
| the same way of working each time (a ticket shape, a report format) | a skill | a long prompt people paste |
| live data, or an action in another system | a connector | a skill that tells people to copy data |
| people look through, compare and approve several things | an MCP App on your connector | long chat text |
| a page others open again later | an artifact | an MCP App, which lives in a chat |
| all of that with one install | a plugin | five separate installs |

## How it works inside

### Which part of a plugin loads where
From Anthropic's [table](https://claude.com/docs/plugins/platform-support):

| Part | Chat (web, desktop, mobile) | Cowork (desktop) | Claude Code |
|---|---|---|---|
| Skills | yes | yes | yes |
| Commands | yes, as a skill | yes | yes |
| Agents, hooks | no, except in the unified Claude experience | yes | yes |
| Remote MCP server with a fixed address | listed; works after you connect it | yes, after you connect it | yes |
| Local MCP server | no | only when the session runs on your computer | yes |
| MCP server address with `${user_config...}` | no | no, if a value has no default | yes, it asks |
| top-level `bin/` | the plugin cannot be installed | the plugin cannot be installed | yes |
| output styles, themes, settings, LSP servers | no | no | yes |

"Unified" means the newer Claude in which chat and Cowork are one. On Team and Enterprise it depends on the setting **Chat and Cowork unified**,
and it is coming in stages ([help](https://support.claude.com/en/articles/16761823-claude-cowork-and-chat-are-one-claude), 2026-12-18).

### Can and cannot

| Piece | Can | Cannot |
|---|---|---|
| Skill | teach a method, carry templates and reference files, start by itself when its description fits | enforce anything; reach a system by itself |
| Connector | read and act with the person's own sign-in | reach a server inside your network, unless it is opened up or an Enterprise plan uses an [MCP tunnel](https://platform.claude.com/docs/en/agents-and-tools/mcp-tunnels/overview) |
| MCP App | show a page with buttons in the chat; call its own connector's tools without a new question | show in Claude Code; load from hosts it did not declare; count on the side panel, which [not every organisation has](https://claude.com/docs/connectors/building/mcp-apps/display-modes) |
| [Artifact](https://code.claude.com/docs/en/artifacts) | be shared, and call connectors, also to change things, with the **viewer's** sign-in | call a local MCP server; show live data to someone without that connector, or outside the organisation |
| Plugin | deliver all of the above with one install | make a surface run a part that it skips |

**A trap with artifacts:** a page that names tools behind a "gateway-style connector" shows empty sections. Atlassian's server shows most
tools only through `discover`, so this may happen there. That is our reading, not a test. Try the address with `?tools=all`.

### Limits for a connector
From [Build an MCP server for Claude](https://claude.com/docs/connectors/building) unless linked:

| | Claude web and desktop | Claude Code |
|---|---|---|
| Size of a tool result | about 150,000 characters | 25,000 tokens, `MAX_MCP_OUTPUT_TOKENS` changes it |
| Time for one call | 240 seconds | `MCP_TOOL_TIMEOUT` |
| Reached from | Anthropic's servers, port 443 | the person's machine, for servers added there |
| Page in the chat (MCP App) | yes | no, text only |
| Question to the person (elicitation) | yes, with MCP version 2026-07-28 ([rules](https://claude.com/docs/connectors/building/elicitation)) | yes |

- **Sign-in:** OAuth, a fixed key in a request header, or none. With a fixed key every member of a Team or Enterprise organisation uses the same
  account at the other end, so use OAuth for anything that writes. The sign-in without a person (`client_credentials`) is not supported. Allow
  `https://claude.ai/api/mcp/auth_callback` as the return address ([sign-in](https://claude.com/docs/connectors/building/authentication)).
- **Tools:** separate tools for reading and writing, names of 64 characters or fewer, a `title`, and `readOnlyHint` or
  `destructiveHint` on each. No text that tells the model how to behave. These are rules of the public directory
  ([review rules](https://claude.com/docs/connectors/building/review-criteria)), and good ones for private servers.
- **MCP version:** forms need 2026-07-28, but some Claude connections still start the older way. Serve both. Python `mcp` 2.x does.

### Skill files
- Required: `name` (lower case, digits, hyphens, 64 characters or fewer, the same as the folder) and `description` (1,024 characters or
  fewer) ([create a skill](https://claude.com/docs/skills/how-to)). Upload a zip with the folder itself at the top.
- A skill you upload by itself may use six fields only: `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`. Any
  other field stops the upload with an error; Claude Code and skills inside a plugin accept more ([fields](https://code.claude.com/docs/en/skills)).
- Our own limit for a description is 250 characters. Say what it does and the words people use when they need it.
- A skill that installs or downloads something can fail on the web. The sandbox has no network by default on new Enterprise organisations, and
  only package managers on Team ([help](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude), 2026-12-11).

### Who says yes to a write
- Each connector tool is set to **Always allow**, **Needs approval** or **Blocked**. In **Manual** mode Claude asks before a "Needs approval" tool; in
  **Auto** it can go ahead unless a check finds the action risky ([approvals](https://claude.com/docs/connectors/interactive)). Auto is becoming the
  default on Team plans, Manual is the default on Enterprise.
- An app may call its own connector's tools when the person clicks, without a further question.
- **Research** can call connector tools without asking. Turn write tools off for it
  ([help](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)).
- In Cowork, "Always allow" for connector tools that write is off until an admin turns it on. A tool without a read-only mark counts as writing
  ([help](https://support.claude.com/en/articles/13455879-use-claude-cowork-on-team-and-enterprise-plans), 2026-12-19).

So a client's question is a help, not a lock. What must never happen without a person belongs in your server:
[who agreed](jira-confluence-ticket-canvas.md#who-agreed-the-part-that-is-easy-to-get-wrong).

### Switches an admin needs to set (Claude, Team and Enterprise)

| Switch | For | Where |
|---|---|---|
| Plugins and skills | any plugin or skill | Organization settings |
| Cloud code execution and file creation | plugins in chat | Organization settings |
| Availability of the plugin: not available, available, installed by default, required | who gets it | Plugins & skills, Inventory |
| Add the connector; block single tools for everyone | connectors | Organization settings, Connectors |
| Enable artifact connectors | artifacts with live data | admin settings |
| Chat and Cowork unified | agents and hooks in chat, tools inside an app | Capabilities |
| Skill and plugin security scanning | a check on each upload (Enterprise) | Plugins & skills, Policy |

Sources: [plugin admin](https://claude.com/docs/plugins/admin), [help article](https://support.claude.com/en/articles/13837433-manage-plugins-for-your-organization)
(2026-12-22), [artifacts](https://code.claude.com/docs/en/artifacts). An **Owner** does this. The role called Admin does not include the plugin settings.

On the Atlassian side an admin also decides which client domains may connect, whether API tokens work, and which tool groups are on.
See [the Jira article](jira-confluence-ticket-canvas.md#atlassians-server).

**Keeping data:** Enterprise keeps chats without an end date unless an admin sets a period; the shortest is 30 days
([privacy centre](https://privacy.claude.com/en/articles/10440198-configure-custom-data-retention-controls-for-enterprise-plans), 2026-12-22). Ask who
decides that before people paste customer text.

### Rolling a plugin out
Two ways, and you may need both ([Anthropic](https://claude.com/docs/plugins/org-rollout)):

| | Organization settings on claude.ai | Managed settings of Claude Code |
|---|---|---|
| Reaches | members in chat and Cowork, and Claude Code signed in with that account (2.1.273 or later) | every machine that gets the settings, also with an API key or another cloud |
| Source | a private or internal GitHub repository, GitLab, or an uploaded zip | a marketplace address |
| Update | a push to the default branch, or **Re-sync**. Tags are not read | marketplace auto-update; raise `version` |
| Go back | revert the push. **Not available** hides it at once | pin or remove it |

- A public github.com repository is not accepted there. Copy a public kit like this one into a private repository first.
- Order that works: your own account, then two or three testers with the zip, then **Available**, and **Installed by default** only when the numbers are
  good. **Required** is for rules, not for conveniences.

### How to test
1. **Files:** `claude plugin validate <plugin>`, and our `package_web.py <folder> --check` for the upload rules.
2. **Does it start?** Five requests that should start the skill and five near misses, each in a new chat. Run them where the readers work: skills start
   differently in chat and in Claude Code.
3. **Is the answer better?** [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals) runs each case with and without the plugin.
   A case with full marks in both columns proves nothing about your plugin.
4. **The connector:** MCP Inspector first, then as a custom connector on your own account
   ([Anthropic's steps](https://claude.com/docs/connectors/building/testing)). A server on your laptop needs a tunnel for that.
5. **The app:** check web, desktop and phone, light and dark, and the text answer in Claude Code.
6. **As a normal member,** not as Owner: many faults show only there.
7. **Bad days:** sign-in expired, no right to the project, server slow, a person says no, a planted instruction in a ticket.

## When it fits, when it does not

| Your readers | Start with |
|---|---|
| product managers on Claude web | two or three skills as a plugin, plus the vendor's connector |
| only developers in Claude Code | the same skills in `~/.claude/skills` or a team marketplace; no upload rules to think about |
| people who may not connect to Jira | skills on pasted text; the skills in this kit work that way |
| Claude through a cloud provider or an API key | managed settings. The claude.ai switches do not reach those sessions |
| one team, one document type | a skill only. A server is a thing someone has to run |

## Take only this piece
Nothing to install: this is a reference. To try the web route with one skill:
1. Look: on claude.ai open **Customize**, then **Skills** or **Plugins**. Can you upload? If not, ask your Owner for the first two switches above.
2. Check: `py -3 plugins/workbench-core/skills/web-packager/scripts/package_web.py plugins/workbench-biz/skills/write-jira-tickets --check`.
   Expected: `portable to claude.ai`.
3. Build: the same command with `--out write-jira-tickets.zip` instead of `--check`. Upload it to your own account.
4. Test: a new chat, some notes, "make Jira tickets from this". Expected: tickets with a **Source** line, then questions.
5. Undo: remove the skill in the same place.

## With GPT / Codex

| | Claude | ChatGPT and Codex |
|---|---|---|
| Skills | `SKILL.md` folder | the [same open format](https://learn.chatgpt.com/docs/build-skills). Upload in ChatGPT on Business, Enterprise, Healthcare and Edu, each upload is scanned ([help](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)) |
| How a skill is found | by its description | in Codex CLI from 0.176.0 the model sees only names and places, unless `omit_skill_descriptions = false`. Give skills names that say the job |
| Plugin | skills, MCP, agents, hooks | [skills and MCP servers](https://learn.chatgpt.com/docs/plugins), one directory for ChatGPT and Codex |
| Own MCP server | an Owner adds it | on ChatGPT web for Business and Enterprise/Edu; only admins and owners publish it to the workspace ([help](https://help.openai.com/en/articles/12584461)) |
| Private server | MCP tunnel, Enterprise | Secure MCP Tunnel |
| Page in the chat | MCP App | the same [MCP Apps standard](https://developers.openai.com/plugins/build/chatgpt-ui), plus OpenAI's own extras |
| Asking before a write | tool setting and mode | depends on the app's permissions and the context; some risky actions are blocked |

One server and one page can serve both, if you keep to the standard and avoid the extras of one vendor. We have not run our template in ChatGPT.

## Tried and dropped

| Tried | Result | Why |
|---|---|---|
| One plugin with skills, hooks and scripts for all surfaces | chat skips the hooks, so the web version silently does less | web plugins hold instructions only |
| Extra fields in `SKILL.md` for a web skill | the upload stops with an error | six fields, checked by script |
| Tool names of one MCP server inside a skill | Atlassian's names changed from v1 to v2 | skills say what to do, not which tool to call |

## Known limits
- We checked our skills with the upload rules and in Claude Code. We did not upload this version to claude.ai or ChatGPT.
- Rows about admin pages come from the vendors' documents; we did not open an Enterprise admin console.
- Pages differ about unified chat because it is being switched on in stages. What your account shows is what counts.

## Sources
Linked where they are used; every page was opened on 2026-12-23. Our own test of the ticket skills:
[ticket-writing-tests](../evidence/ticket-writing-tests.md). Related: [Jira and Confluence ticket canvas](jira-confluence-ticket-canvas.md),
[guide 25](../howto/25-package-a-skill-for-the-web.md), [guide 26](../howto/26-enable-an-enterprise-mcp-server.md).
