---
title: Ponytail, less code for coding agents
topic: tokens
summary: What the ponytail coding rules save on Opus and Sonnet 5.6, why rules in the system prompt plus a code map beat a hook, how to switch it on per agent, plugin and matcher settings, levels and limits.
when: Agents write your features and fixes and add more than you asked for. Not for documents or explanations.
status: current
tested: 2026-12-22
evidence: docs/evidence/ponytail-tests.md
applies_to: [claude-code, codex]
take: [plugins/workbench-core/skills/ponytail, plugins/workbench-core/scripts/ponytail_auto.py]
---
# Ponytail: less code for coding agents

## In short
- [Ponytail](https://github.com/DietrichGebert/ponytail) (MIT) is a short rule text: build only what is asked, use what is already there, write the smallest complete change.
- **It cuts the cost of small coding jobs by 24 to 27% on the 5.6 models at `high`,** with the same completeness. On Opus 5.5 at `xhigh` it was more than half; on Sonnet 5.5 at `high` it was 23%.
- **How the rules arrive decides the saving.** Best: in the system prompt from the start, with a map of the code base. A hook that waits for the first *write* loses nearly all of it.
- Give it to agents that build. Leave it out of search, review, reports and explanations.

## What we do and why

| Where | How the rules arrive | Measured on 5.6 `high` (Sonnet, Opus) |
|---|---|---|
| Build agents (`flagship`, `implementer`) | the full text inside the agent file, plus the code map when the agent starts | 0.76 and 0.73 of the cost |
| Main session | a hook adds text and map once, at the first **read or write** of a code file | 0.85 and 0.91 |
| All other agents | nothing | explanations lost points in our tests, and there is no code to save on |

Per ticket: Sonnet $0.147 to $0.114, Opus $0.380 to $0.288. Source lines fall from 91-99 to 53-67. Completeness 2.96 to 3.00 of 3 in all these arms.

At `medium` the saving is 14% on Sonnet and 21% on Opus. On Fable 5.2 at `high` it was 50%. **The less a model over-builds, the less there is to cut.**

**Where the saving comes from:** fewer turns. A smaller change needs fewer tool calls, and each turn reads the whole conversation again. Short answers in the chat save nothing: there it cost 1 to 6% more.

## How it works inside

**The text** (version 5.3.2, level `full`, about 2,900 characters) is a ladder. The agent takes the first option that fully works: skip it, reuse a helper of this code base, standard library, installed dependency, one line, minimum code. It also says what never to cut: input checks, error handling that prevents data loss, security, accessibility, anything the user asked for.

**The map** is a list of functions, classes and exports, one line per folder, at most 2,000 characters. A small Node script makes it from `git ls-files` and one pattern per language. No model, no index. Shared folders come first. It cut a further 13% on Opus and 18% on Sonnet (5.5), because "use what is there" then costs no search. It misses nested and generated definitions.

**Three ways to switch it on:**
1. **In the agent file:** the text between two marker lines, so a hook can see that it is there.
   ```
   <!-- ponytail:full -->
   ...rules...
   <!-- /ponytail -->
   ```
   Plus a `SubagentStart` hook with the matcher `flagship|implementer` that prints only the map.
2. **Own hook in the main session.** One script on three events:
   - `PostToolUse` for `Read`, `Write`, `Edit`, `MultiEdit`, `NotebookEdit`: if the file is source code and this session has no marker yet, print rules and map as `additionalContext` and write the marker.
   - `UserPromptSubmit`: the same for a prompt with clear build intent.
   - `SessionStart` with source `compact`: delete the marker, because a compaction can drop the text.
   It skips agents that carry the text and agents that never build.
3. **The plugin from its author.** Rules and map at the start of every session.

**Why a hook is weaker:** the text arrives as a message in the middle of a conversation, after the agent has begun to plan. With a write-only trigger it cost 0.85 and 0.96 of the bill on 5.5; with `Read` added 0.62 and 0.66; in the system prompt with the map 0.36 and 0.41.

## When it fits, when it does not
- **Fits:** new features, fixes and refactors done by an agent in several turns, above all where a model likes to add options and layers nobody asked for.
- **Does not fit:** explanations, runbooks, documents, reviews, single questions. In our first round about 12% of explanations lost a point.
- **House rules win.** If your company wants interfaces, logging or audit trails, the text must say so; the kit's version does.
- **Ask for tests when you want them.** Agents wrote far fewer test lines (78 to 19 a session on Opus 5.5).
- On one-file jobs with Sonnet at `low` the whole ticket costs $0.096. There is little left to save.

## Take only this piece
1. **Look.** `claude plugin list` (is ponytail there already?), and search your agent files for `PONYTAIL` or `ponytail:full`. Two copies in one agent cost tokens and gain nothing.
2. **Back up** the agent files and `settings.json`.
3. **Pick one:**
   - **Agents only (what we would start with):** put the text of `plugins/workbench-core/skills/ponytail/SKILL.md` between the two markers in the files of the agents that build.
   - **Plugin:** needs `node` and `git` on the PATH.
     ```
     claude plugin marketplace add DietrichGebert/ponytail
     claude plugin install ponytail@ponytail
     ```
     Keep its defaults (level `full`, map on). If agents already carry the text, stop the double copy in `settings.json`, `env`:
     `"PONYTAIL_SUBAGENT_MATCHER": "^(?!(workbench-core:)?(flagship|implementer)$)"`.
     With `"^(none)$"` the plugin gives it to no agent at all.
4. **Check** in a **new** session inside a repository. Ask without tools: "Is a rule set called ponytail active, at which level, and what comment do you write for a shortcut?" Expected: active, full, `shortcut: <the limit>, <when to upgrade>`. With the map: a section called "Codebase map". An open session still has the old agent text.
5. **Undo:** put the files back, or `claude plugin uninstall ponytail@ponytail`.

**Without anything to install,** these 56 words did as well as ponytail 4.10 on Opus 5.5 and better on Sonnet 5.5 at `high` (they were tuned on the same tickets, so expect less, and they were not tested on 5.6):

> Be brief. Follow YAGNI: build only what is asked, and prefer the standard library and the simplest solution that meets every stated requirement. Never drop input validation, security checks, or error handling that prevents data loss. When asked to explain, teach, review, or write a procedure or runbook, be complete: keep every step and say why.

## With GPT / Codex
- The author ships a Codex version: `codex plugin marketplace add DietrichGebert/ponytail`, then `codex plugin add ponytail@ponytail`. Open `/hooks` and trust its two hooks, or they never run.
- Without the plugin: put the text into `developer_instructions` of the agent's TOML file. That is the "from the start" form.
- **We have no measurement on a GPT model.** Test it on your own tickets.

## Tried and dropped

| Tried | Result | Why dropped |
|---|---|---|
| Hook at the first write only | 0.85 (Opus), 0.96 (Sonnet) on 5.5 | too late |
| Level `ultra` | 1.05 and 1.02 of `full` | no gain, worse explanations |
| Rules in an output style | 1.09 and 1.04 of the plugin | no gain |
| Together with caveman | about 48% of explanations incomplete | quality |
| Rules in every session from the start | not switched on for the main session | only 11% of our sessions write code |
| Judging it on single answers | "does not pay", wrong | see lessons in the [tests](../evidence/ponytail-tests.md) |

## Known limits
- Twelve small tickets on one web template, one session per cell on 5.6. Long tasks were not tested.
- Nearly all sessions got full marks for completeness, so a small loss would not show.
- The test had no shell. Code read through `cat` or `grep` does not fire a `Read` hook, so the main-session number is optimistic.
- Version 5.4.0 (2026-12-12) is current upstream; we measured 5.3.2.

## Licence
Ponytail is MIT, Copyright (c) 2026 DietrichGebert. Copies of the text or of the map script must keep the notice; ours is in `plugins/workbench-core/skills/ponytail/LICENSE.txt`.

## Sources
[Ponytail repository](https://github.com/DietrichGebert/ponytail), README at v5.4.0, read 2026-12-23. The author's own test: Opus 5.5, cost -26%, code -53%, risky logic with a test 98% against 68%. All our rounds: [ponytail tests](../evidence/ponytail-tests.md).
