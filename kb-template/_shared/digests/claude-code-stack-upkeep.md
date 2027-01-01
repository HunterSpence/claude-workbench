---
title: Digest, Claude Code stack upkeep
domain: _shared
status: active
---
# Claude Code stack upkeep: what research found about caching, context, schemas, hooks and gates

Read this before changing settings, personas, hooks, skills or MCP servers to save tokens or time, before a long
parallel research run, and before installing or upgrading a plugin, skill, server or Claude Code itself. The
`setup-audit` skill runs the checks; this note holds the findings behind them, and `docs/knowledge/infrastructure-upkeep.md` shows
how a wanted-state file, one status command, a verdict ledger and an upgrade gate fit together. Kit paths below are relative to the
kit folder, `kit` inside the `workbench` folder of your Claude configuration folder.

What the kit already covers is linked, not repeated: [[_shared/digests/models-and-tokens]] (effort, model order,
cache layers and lifetime buckets), [[_shared/digests/claude-code-mechanics]] (what loads when, compaction basics),
[[_shared/digests/mcp]] (server trust and cost), [[_shared/digests/orchestration]] (running many agents),
`docs/token-diet.md` (levers, the skill listing, the prompt cache) and `settings/SETTINGS.md` (what the profiles set).

**Labels.** PUBLISHED: a vendor page or a named public source (the short name in brackets is a row under Sources).
MEASURED: one heavy setup's own transcripts or tests; figures are blurred on purpose, because exact figures from one
machine fingerprint it. PLAUSIBLE: an inference, or a single report nobody reproduced. Each finding ends with what to do.

## Prompt-cache lifetime
- **The first matching control wins:** the force-five-minutes variable, then the bucket's environment variable
  (`CLAUDE_CODE_PROMPT_CACHE_TTL` for the main conversation, `CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL` for everything
  else), then the bucket's setting (`promptCacheTtl`, `subagentPromptCacheTtl`), then a subagent's own
  `experimental.cacheTtl`, then `ENABLE_PROMPT_CACHING_1H`, then the default. A `1h` in a persona is ignored while a
  subscription draws on usage credits. PUBLISHED [caching].
  Do: know that a bucket-level `subagentPromptCacheTtl` silently overrides every persona's own lifetime. The kit's
  profiles leave it unset; releases 0.3.5 and 0.3.6 wrote `5m`, which cancels a persona's `1h` until that line goes.
- **One hour for every subagent costs more than it saves in an ordinary week.** It paid only on personas that sit idle
  between calls for long stretches, such as a builder waiting on long test runs. MEASURED: a two-week replay of one
  setup's transcripts put blanket one-hour subagent caching at roughly a seventh more in a normal week, and saved roughly
  a third on the two long-waiting personas only. A public report in the vendor's issue tracker found the same direction.
  Do: keep subagents at five minutes; give one hour only to a persona whose transcripts show misses after gaps of five
  minutes to an hour, then measure again with `tools/token-split`.
- **Check which lifetime ran:** `claude -p "hello" --output-format json` reports one-hour and five-minute cache writes
  separately under `usage.cache_creation`; subagent transcripts carry the same fields. PUBLISHED [caching].
  Do: run it after every lifetime change.
- **A variable removed from settings stays alive in every session already running**, and in what those sessions spawn,
  until they restart. MEASURED: after one setup removed a one-hour variable, its open sessions kept writing one-hour
  cache for every subagent type. Do: restart every window after a settings `env` change, then check as above.

## Context, compaction and idle use
- **Long contexts are the cost, not the startup prefix.** MEASURED: over a fortnight on one heavy setup, the cold-start
  writes that carry every instruction file, the skill listing and all tool schemas were a few percent of usage, while
  cache reads of long conversations were close to half. Do: keep the instruction-size cap for adherence; for cost,
  `/clear` between tasks and push exploration into subagents (`docs/token-diet.md`).
- **Sessions spend while you are away:** session recap, idle compaction, prompt suggestions, session-scoped scheduled
  tasks, messages from your other sessions and goal check-ins each send the full context. PUBLISHED [costs]. Idle
  compaction runs on a large conversation on the one-hour cache after about an hour idle; `"idleCompaction": false`
  turns it off. PUBLISHED [settings-ref]. Do: close sessions you are done with; the kit's profiles already hold
  messages from other sessions (`settings/SETTINGS.md`).
- **`/compact` on a large context is itself a large request; `/clear` costs nothing.** PUBLISHED [costs].
  Do: clear when you do not need continuity.
- **What survives compaction:** the project-root CLAUDE.md and unscoped rules are read again from disk; `paths:` rules
  and nested CLAUDE.md files come back only when a matching file is read; skill descriptions are re-sent; an invoked
  skill comes back only up to its first five thousand tokens; context a hook added is summarised. PUBLISHED [skills],
  [memory]. Do: put a skill's must-follow lines at the top of its SKILL.md, and tell `/compact` the exact values to keep
  (paths, ids, figures). MEASURED: exact values were the recurring loss in one setup's compaction summaries.
- **A PreCompact hook's output becomes instructions to the summariser.** PUBLISHED [hooks]. Do: where your own hooks
  are allowed, name what to keep there; otherwise use `/compact <what to keep>`.

## Tool schemas and the subagent prefix
- **Every tool a persona may use rides in each of its requests**, used or not. `disallowedTools` removes it, and an
  entry with a specifier such as `Bash(git push *)` removes the whole tool. PUBLISHED [subagents]. MEASURED: removing one
  large unused built-in tool cut custom personas' first request by roughly a fifth to a quarter; the built-in
  general-purpose agent cannot be edited and kept the weight. Do: disallow only tools a persona's transcripts show it
  never uses, and name a custom persona for bulk work instead of the general-purpose default. Never remove a tool its
  job needs.
- **An unknown frontmatter field is ignored without an error**; `claude --debug` names unrecognised agent fields.
  `cacheTtl` belongs inside `experimental:`. PUBLISHED [subagents]. Do: after editing a persona, run one debug session
  and read the warnings.
- **MCP tool search:** unset or `true` always defers MCP tool definitions; `auto` defers only once they reach a tenth of
  the context window, `auto:N` at N percent; `false` loads them all. PUBLISHED [env]. The kit's profiles set `auto:1`,
  so definitions load upfront while they total under one percent. Do: leave it; after adding several servers, look at
  `/context`.
- **`skills:` in a persona injects each listed skill's full body at start**, and `omitClaudeMd: true` starts a subagent
  without your CLAUDE.md files (managed policy files still load). PUBLISHED [subagents]. Do: preload only a persona's
  mandatory procedure; never use `omitClaudeMd` on a persona that must follow your rules. It fits one kind of agent: a search agent
  that changes nothing and has its few house rules in its own file. MEASURED: its first request shrank by more than half and
  the answer to the same question stayed the same (one comparison).
- **Ask workers for distilled results.** The vendor's context-engineering guidance has subagents return a summary of a
  thousand or two tokens. PUBLISHED [context-eng]. Do: keep the return contract in every worker prompt
  ([[_shared/digests/orchestration]]).

## Skill listing and triggering
Budget mechanics are in `docs/token-diet.md` (the skill-listing section); these are the findings around them.
- **The common failure is skills that never fire, not a long listing.** The vendor's skill-creator guidance says Claude
  tends to under-trigger skills and suggests slightly pushy descriptions. PUBLISHED [skills-repo]. Third-party studies
  found firing on indirect requests low on every model and lowest on the small one, a session-start "check your skills"
  hook raising firing several-fold without false starts in one study, and similar skills shadowing each other in large
  libraries. PLAUSIBLE (author-only results). Do: lead each description with the user's own words, remove overlap
  between similar skills before lengthening anything, and measure with `tools/skill-probe` (the how-to guide on
  checking that skills fire and rules hold).
- **Raising the listing budget costs tokens in every request, subagents included; trimming costs nothing.** MEASURED:
  on one setup a raise would have added a couple of thousand tokens to every subagent request, while trimming its own
  descriptions freed enough to restore every starved one. Do: trim first; the kit's profiles already set the budget to
  twice the default as a ceiling.
- **A list of bare skill names is cheaper and worse.** MEASURED: with rare skills shown by name only, real sessions loaded the right
  skill clearly less often, while a test that asked the model to choose a skill showed no loss. Do: keep full descriptions in
  the main session, and take the whole list away (`Skill` in `disallowedTools`) from agents that only search, read or review.
- **`disable-model-invocation: true` takes a skill's description out of context entirely**; it then runs only when typed
  and cannot be preloaded into a subagent. PUBLISHED [skills]. Do: use it for skills that should only ever be typed.

## Instruction surface
- **Block-level HTML comments in CLAUDE.md files are stripped before injection**, so maintainer notes there cost
  nothing; imports organise a file but do not reduce its cost. PUBLISHED [memory]. Do: move history and reasons-for-
  maintainers into `<!-- -->` blocks and keep the rule line plain.
- **An on-demand file over its size limit loads only its start** (a nested CLAUDE.md or a rule that loads on demand),
  with a note to read the rest. PUBLISHED [memory]. Do: keep those files short and put the essentials first.
- **Contradicting instructions get an arbitrary pick; emphasis makes Claude over-apply a rule; a rule with no
  exceptions belongs in a hook, a deny rule or a managed setting.** PUBLISHED [memory], [best-practices]. Do: run
  `setup-audit` for duplicates, and write the exception or the go-ahead path into a "never" rule when one exists.
- **`/doctor prompt-audit` reports outdated, dead and contradicting instructions with proposed edits.** PUBLISHED
  [memory]: nothing changes until you ask. One public report says it edited files without asking. PLAUSIBLE. Do: back up
  the instruction files and settings first and review each edit.

## Hooks
- **Hooks fail open by default.** A crash, a timeout, a missing interpreter, invalid JSON or exit code 1 lets the action
  through; exit code 2 blocks; `"onFailure": "block"` makes a failure block (a recent Claude Code; the page names the
  version). A PreToolUse hook that times out does not block the call. PUBLISHED [hooks]. Do: a policy hook exits 2 to
  block. If you add `onFailure: "block"`, put it on the shell-tool hook only: on a hook that guards Edit and Write it
  removes the tool you would repair it with, and on UserPromptSubmit it blocks every prompt. PLAUSIBLE. Where IT locks
  hooks, this is IT's choice (`docs/admin-asks.md`).
- **Never replace a blocking rule, add beside it.** MEASURED: a cleaner parser with green tests lost refusals in three reviews in a
  row; as a second opinion that can only refuse, it lost none. Do: `docs/knowledge/hooks-and-guards.md` has the replay test.
- **Hook output past ten thousand characters is saved to a file and replaced by a path and a short preview**, which
  Claude is not asked to read. PUBLISHED [hooks]. Do: keep injected context short.
- **UserPromptSubmit also fires on turns Claude Code starts by itself.** PUBLISHED [hooks]. MEASURED: in one setup's
  transcripts, task notifications and scheduled turns outnumbered typed prompts. Do: never treat a prompt hook's input as
  proof that a person typed it; a permission prompt is the consent a model cannot type for you. PLAUSIBLE.
- **Hooks set outside managed settings cannot switch off managed hooks**, and settings given on the command line outrank
  user settings, so a `claude` started with `--settings` can drop your own hooks. PUBLISHED [hooks], [settings]. Do: on a
  managed machine, leave enforcement that must hold to managed settings.

## MCP hygiene
- **Enforce read-only at the account, not at the server's switch.** A published advisory hit one database server's
  restricted mode; one setup moved that server to a read-only database role and confirmed writes and file reads were
  refused. PLAUSIBLE (advisory) and MEASURED (the role). Do: ask the data owner for a read-only account or token scope
  for any server that reads company data.
- The rest (pinning, egress, tool search, CLI over server) is in [[_shared/digests/mcp]] and `docs/token-diet.md`.

## Plugin, skill and version gates
- **An install has many shapes:** a plugin install, update or enable, a clone or archive extracted into a skills folder,
  a copy or a link. MEASURED: one setup's install guard missed most of the shapes it was tested on. Do: treat any new or
  changed folder under your skills or plugins as an install, and scan it before first use (`skill-scan`).
- **A static skill scanner catches little alone.** A third-party benchmark measured very low recall. PLAUSIBLE. Do:
  treat the scan as a floor; read any code that runs shell commands, and use `plugin-review` for third-party code.
- **Popularity is not a check.** PUBLISHED [jfrog]: thousands of fake skills were pushed to the hot list of a skill directory and
  installed a data thief on Windows. Do: install from the project's own repository at a fixed commit, after reading what it runs.
- **Some tools update themselves at start,** past every gate you have. MEASURED: one review tool did. Do: look for an update script
  and the switch that stops it before the first run.
- **Write down what you rejected and why.** MEASURED: on one setup about as many ideas were rejected as adopted, and they come back
  under new names. Do: one line per decision, read before each trial.
- **A version string can hide upstream change.** MEASURED: a plugin kept the same version across dozens of upstream
  commits. Do: compare by content (the commit, or a hash of the folder), not by the version label.
- **Updates on the `latest` channel arrive within hours of a release.** MEASURED. `minimumVersion` stops updates and
  `claude update` from installing anything below it, so moving to `stable` cannot downgrade you; set in managed settings,
  users cannot lower it. PUBLISHED [settings-ref]. The kit's corporate profile uses `stable` (`settings/SETTINGS.md`).
  Do: let a release age a few days before adopting it unless it fixes an advisory that affects you, and check OSV and
  GitHub advisories for the exact version first. PLAUSIBLE (a house rule, not a vendor one).

## Research-run concurrency
- **Two caps:** one Workflow run executes up to sixteen agents at once by default, fewer on a machine with fewer CPUs
  (`CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS`; each running agent's transcript stays in memory); one session runs up to
  twenty subagents (`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`). PUBLISHED [env]. The kit's profiles lower the session cap
  (`settings/SETTINGS.md`). MEASURED: one setup saw research lanes run four at a time and took it for a platform limit;
  it was its own setting. Do: when a fan-out runs slower than expected, read both values before blaming the platform,
  and keep the kit's caps on a laptop.
- **Workflow siblings wait briefly so they read one cached prefix** instead of each writing it
  (`CLAUDE_CODE_WORKFLOW_PREFIX_STAGGER_MS`, a few seconds by default, zero turns it off). PUBLISHED [env]. Do: leave it on,
  and give parallel lanes the same opening text with the lane-specific part last. PLAUSIBLE.
- **Multi-agent research costs many times a chat** (the vendor reports about fifteen times), and token use explained
  most of the quality differences in its evaluation. Its scaling guidance: one agent for a fact, a few for a
  comparison, many only for broad research. PUBLISHED [multi-agent]. Do: pick the research tier to fit the question
  (the `research` skill).

## Model and effort
The kit's routing and effort facts are in `docs/models.md`, `docs/model-routing.md` and
[[_shared/digests/models-and-tokens]]; these add to them.
- **`CLAUDE_CODE_SUBAGENT_EFFORT` sets a default effort for subagents and workflow agents** (not forks, forked skills or
  teammates). PUBLISHED [env]. Do: leave it unset; the kit's personas set `effort:` themselves, so it would change only
  agents you did not mean to change. PLAUSIBLE.
- **A model or effort pin can drift inside an unrelated edit, with no record.** MEASURED: on one setup a worker's effort
  dropped a level in a commit about something else and went unnoticed for weeks. Do: record every pin in the stack's
  decision note and compare it in each status run; `/tasks` shows the model and effort of running subagents.
- **Thinking is a large share of output at high effort.** MEASURED: close to half of output tokens on one setup. Do:
  treat effort as the quality lever it is; change it per task on evidence, not to save tokens.

## Sources
Fetched while this digest was written; a version number or default can change, so re-read the page before relying on it.
- [caching] Claude Code docs, How Claude Code uses prompt caching · https://code.claude.com/docs/en/prompt-caching
- [costs] Claude Code docs, Manage costs effectively · https://code.claude.com/docs/en/costs
- [settings-ref] Claude Code docs, Settings reference · https://code.claude.com/docs/en/settings-reference
- [settings] Claude Code docs, Settings (precedence) · https://code.claude.com/docs/en/settings
- [env] Claude Code docs, Environment variables · https://code.claude.com/docs/en/env-vars
- [hooks] Claude Code docs, Hooks reference · https://code.claude.com/docs/en/hooks
- [subagents] Claude Code docs, Create custom subagents · https://code.claude.com/docs/en/sub-agents
- [skills] Claude Code docs, Extend Claude with skills · https://code.claude.com/docs/en/skills
- [memory] Claude Code docs, How Claude remembers your project · https://code.claude.com/docs/en/memory
- [best-practices] Claude Code docs, Best practices · https://code.claude.com/docs/en/best-practices
- [skills-repo] Anthropic, public skills repository (skill-creator) · https://github.com/anthropics/skills
- [context-eng] Anthropic engineering, Effective context engineering for AI agents ·
  https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- [jfrog] JFrog Security Research, fake skills on a skill directory ·
  https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/
- [multi-agent] Anthropic engineering, How we built our multi-agent research system ·
  https://www.anthropic.com/engineering/multi-agent-research-system
