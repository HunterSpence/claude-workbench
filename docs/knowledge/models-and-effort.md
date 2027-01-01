---
title: Models and effort
topic: models
summary: Which Claude or GPT model to use for which kind of work, at which effort level, what each costs, how to pin models when a company blocks Opus 5.6, what breaks in API code, refusals and fallback.
when: Before you pin a model or an effort level, and when your company allows only some models.
status: current
tested: 2026-12-23
evidence: docs/evidence/model-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take: [docs/engineering/routing-method.md, tools/lane-cost]
---
# Models and effort

## In short
- **Opus 5.6 at `high`** for hard work, final checks, research reports and security. **Sonnet 5.6 at `high`** for planned code and for collecting. **Opus 5.6 at `low`** for web search. **Haiku 5.5 at `high`** for reading text that is handed over.
- **Stop at `high`.** The step to `xhigh` costs 1.5 to 1.7 times as much for 1 to 3 points. `max` costs another 2.4 to 3.5 times.
- **Write the alias in agent files** (`opus`, `sonnet`, `haiku`), not the full id. In a company that has not allowed Opus 5.6, Claude Code then runs the newest version that is allowed.
- **Check from the transcript which model ran.** Never ask the model.
- In Codex, published numbers put the knee at `medium` to `high` for GPT-6.3 Astra and at `high` to `xhigh` for GPT-6.2 Sol. We have not tested GPT-6 ourselves.

## What we do and why

### The Claude models
Prices per million tokens, read from the [price page](https://platform.claude.com/docs/en/about-claude/pricing) on 2026-12-23. All have a 1M-token window and write at most 128K tokens.

| Model | Id | Input | Output | Cache read | Cache write, 5 min / 1 h | Default effort: API / Claude Code | Needs Claude Code |
|---|---|---|---|---|---|---|---|
| Opus 5.6 | `claude-opus-5-6` | $4 | $20 | $0.20 | $5 / $8 | medium / medium | 2.1.354 |
| Sonnet 5.6 | `claude-sonnet-5-6` | $2 | $10 | $0.10 | $2.50 / $4 | medium / medium | 2.1.354 |
| Haiku 5.5, prompt up to 100K | `claude-haiku-5-5` | $0.10 | $0.50 | $0.01 | $0.125 / $0.20 | medium / medium | 2.1.293 |
| Haiku 5.5, prompt over 100K | `claude-haiku-5-5` | $0.50 | $2.50 | $0.05 | $0.625 / $1 | medium / medium | 2.1.293 |
| Fable 5.2 | `claude-fable-5-2` | $8 | $40 | $0.20 | $10 / $16 | high / medium | 2.1.321 |
| Opus 5.5 | `claude-opus-5-5` | $4 | $20 | $0.20 | $5 / $8 | medium / medium | 2.1.280 |
| Sonnet 5.5 | `claude-sonnet-5-5` | $2 | $10 | $0.10 | $2.50 / $4 | high / medium | 2.1.284 |

5.6 costs the same per token as 5.5. It saves money because a lower effort level now does the work, mostly on long tasks. On our small tickets it was not cheaper, and completeness was a tie. The batch interface takes half off. Ids on other clouds: [model ids and prices](../models.md).

### Which model for which work
The routing table names the first choice. The agent file carries the alias, so it also works where 5.6 is not allowed yet.

| Work | Kit agent | First choice | Alias, effort | Why |
|---|---|---|---|---|
| Read, extract, classify text that is handed over | `scout` | Haiku 5.5 | `haiku`, high | about 0.07 times Sonnet's cost on a labeling job, similar agreement |
| Web search | `searcher` | Opus 5.6 | `opus`, low | same quality as `high`, 25% cheaper, 33 turns against 128 for Sonnet |
| Collect from files, logs, sites, tools | `breadth` | Sonnet 5.6 | `sonnet`, high | cheap turns in long loops |
| Write a planned slice of code | `implementer` | Sonnet 5.6 | `sonnet`, high | as complete as Opus for 0.41 times the cost |
| Hard build, change that cannot be undone, final document | `flagship` | Opus 5.6 | `opus`, high | 5 points over Sonnet at `high` in the coding index |
| Research report | `researcher` | Opus 5.6 | `opus`, high | opened its sources again and caught wrong findings |
| Operations on a machine | `ops-runner` | Opus 5.6 | `opus`, high | published terminal tests |
| Security review | `security-auditor` | Opus 5.6 | `opus`, high | same tests; read the row on safety filters below |
| Final check, verdict, tie-break | `blue-verify` | Opus 5.6 | `opus`, high | a wrong verdict costs more than the tokens |
| Attack a plan | `red-team` | Sonnet 5.6 | `sonnet`, high | another model than the builder makes other mistakes |
| Independent alternative | `green-team` | Sonnet 5.6 | `sonnet`, high | it has to be another model than the builder's, and it must not see the builder's work |

- **Unsure which row? Take the more careful one.**
- **When Sonnet at `high` is not enough, go to Opus at `low`,** not to Sonnet at `xhigh`: 0.66 times the cost and 3 points more in published tests.
- **Haiku never** gets facts from memory, tool loops, code, security, verdicts or final documents. At `max` it costs more than Sonnet 5.6 at `medium` and scores 20 points less.
- **Fable 5.2** loses to Opus 5.6 on most published tests at 2.2 to 4.1 times the cost at the same effort level. We kept one seat for it, the independent alternative, and ended that on 2026-12-26: too expensive for what it found. Use it only when somebody names it. It may bill usage credits: without a question in headless runs.
- **Clinical work, and long Word, Excel or PowerPoint work at the top level:** Opus 5.5 still scores higher there. Test your own before you move it.

### Where effort stops paying

| Step | Opus 5.6: cost, points | Sonnet 5.6: cost, points |
|---|---|---|
| low to medium | 1.19x, +0.4 | 1.30x, +2.7 |
| medium to high | 1.33x, +1.8 | 1.80x, +4.2 |
| high to xhigh | 1.50x, +0.8 | 1.68x, +2.5 |
| xhigh to max | 3.47x, +3.2 | 2.40x, +2.0 |

Average over eight published benchmarks. Anthropic advises to start at `medium` and test upward. We start at `high`, because a failed task costs more than the step. **If your usage limit is tight, `medium` on Opus 5.6 is the first place to save:** a quarter less for about two points.

Exceptions: a slice that failed its check twice, and a question where the user asks for the biggest effort. Both may run at `xhigh`. The owner also runs the main session at `xhigh`; that is a preference, not a result.

### The GPT models
Prices per million tokens and effort levels from [OpenAI's pages](https://developers.openai.com/api/docs/pricing), read 2026-12-23. A prompt over 272K tokens doubles the input and cache price and makes output 1.5 times as dear.

| Model | Input / output | Cached input | Effort levels | OpenAI's description |
|---|---|---|---|---|
| `gpt-6.3-astra` | $8 / $40 | $0.40 | low to max; default medium | hardest end-to-end work |
| `gpt-6.2-sol` | $2 / $10 | $0.10 | rejects `none`; **full list and default not confirmed** | everyday coding, writing |
| `gpt-6.1-terra` | $1 / $5 | $0.05 | none to max; default medium | writing, visual work, computer use |
| `gpt-6-luna` | $0.10 / $0.50 | $0.01 | none to max; default medium | clear, repeatable, high-volume tasks |

Codex adds a level `ultra`: it starts subagents by itself.

## How it works inside

### Which model an agent gets
First that applies: the `model` passed in the call, `model:` in the agent file, `CLAUDE_CODE_SUBAGENT_MODEL`, the main conversation's model. Before Claude Code 2.1.251 the variable came first and flattened every agent.

### Which effort it gets
1. `CLAUDE_CODE_EFFORT_LEVEL`. **Never set it:** it overrides every agent.
2. The agent's `effort:` line.
3. For a session: `/effort`, then `--effort`, then the saved level in `modelSettings`, then the model's default (`medium` on all current models).

A top-level `effortLevel` in user settings is ignored by every model from 5.5 on. `/effort` confirmed with Enter saves the level for every new session; press `s` to change this session only.

### What an alias does
- On the Anthropic API `opus` is Opus 5.6, `sonnet` Sonnet 5.6, `haiku` Haiku 5.5, `fable` Fable 5.2. On Bedrock, Google Cloud and Foundry `haiku` is still Haiku 4.5.
- If the company's list (`availableModels`) or its model switch blocks that version, the alias becomes the newest allowed version of the same family.
- A blocked **full id** gets no such swap. An agent then runs on `CLAUDE_CODE_SUBAGENT_MODEL`, and if that is not set, on the model of the main conversation. The main session starts on the default. So a pinned checker can silently become the same model as the builder.
- The swap inside a family works on the Anthropic API and Claude Platform on AWS.
- `ANTHROPIC_DEFAULT_OPUS_MODEL` and its siblings change what an alias means. They cannot point outside the company's list.

### Settings that match this page
```json
{
  "env": { "CLAUDE_CODE_SUBAGENT_MODEL": "sonnet" },
  "fallbackModel": ["sonnet"],
  "modelSettings": {
    "claude-opus-5-6":   { "effortLevel": "high" },
    "claude-sonnet-5-6": { "effortLevel": "high" }
  }
}
```
Head of an agent file:
```yaml
model: opus
effort: high
```
The full id `claude-sonnet-5-6` works in both places too; use it when you want a fixed version more than an automatic one.

## When it fits, when it does not

### In a company: check this first
- **Enterprise plans start on Opus 5.5.** Opus 5.6 can be picked only after the organisation allows it.
- **Opus 5.6 needs 30-day data retention.** Without it the API answers with an error, unless Anthropic made the organisation eligible. Sonnet 5.6 has no such rule in the pages we read.
- Managed settings can also list models (`availableModels`), block single ones (`deniedModels`) and cap effort (`maxEffortLevel`).
- **How to see it:** open `/model`. If Opus 5.6 is missing or grey, it is not allowed. Use the Sonnet 5.6 rows and let the alias pick Opus 5.5. **Never work around a block; ask.**
- On Opus 5.5, `xhigh` was our level for `flagship` and `blue-verify`. If the alias gives you 5.5, consider raising those two.

### When a model refuses or is not there

| What happens | What Claude Code does | What to do |
|---|---|---|
| Overloaded or not available | tries `fallbackModel`, at most three entries, for this turn only | keep one entry that is allowed |
| A safety filter flags the request (security, biology, code-breaking, model research) | runs it again on an older model and **stays there** until `/model` | switch back; a security review may have run on Opus 4.8 |
| `switchModelsOnFlag` is `false` | asks you; a subagent fails instead | leave the default if agents work alone |
| An agent refuses a harmless task | | run it on the other family once, worded plainly, and say so in the result |
| Usage limit | every new agent fails the same way | stop starting agents |

**A fallback silently changes who gave a verdict.** Our checking agents start each verdict with the model they run as.

### What breaks in code that calls the API
Only if you call the Claude API yourself. Coming from 5.5:
- An edited earlier turn returns a 400: thinking blocks are tied to everything before them. Only append.
- Structured output can end with `stop_reason: "schema_enforcement_failed"`. Check it before you parse, and retry.
- Most schema keywords outside JSON Schema, such as `nullable`, return a 400.
- **Sonnet 5.6:** thinking can no longer be switched off; `between_tools` returns a 400. A reply can start with a thinking block, so pick blocks by type, not `content[0]`. Thinking counts toward `max_tokens`.
- **Opus 5.6:** thinking blocks do not carry over to other models or accounts. The 300K batch output header has no effect.
- Some names of MCP servers are refused (`localhost:8080` holds a colon).

Already so on 5.5: `thinking: disabled` and thinking budgets are rejected. In Claude Code run `/claude-api list what breaks moving to claude-opus-5-6. Don't edit code.`

### How 5.6 behaves differently
Anthropic publishes a prompt text for each of these. Add one only when you see the problem: each has a price.

| You see | Measured effect of the text (Anthropic's own tests) |
|---|---|
| Opus 5.6 reads far more than the task needs in document or web work | cost down 10 to 33%, web research scores slightly lower; not for coding |
| Opus 5.6 writes too short for legal or audit work | more complete, 15 to 25% dearer |
| Sonnet 5.6 searches the web too much | web calls and input tokens down by 30% or more |
| Commands that run longer than five minutes | one-hour cache instead of a text: 20 to 25% cheaper |

Sonnet 5.6 costs about 10% more than 5.5 at the default level in Claude Code, because it reads more. The texts are in the guides for [Opus 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6) and [Sonnet 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6), read 2026-12-22.

## Take only this piece
1. **Look.** `claude --version`, `/model`, and the `model:` and `effort:` lines of your agent files (`%USERPROFILE%\.claude\agents\*.md`). A pin the user chose on purpose wins.
2. **Back up** `settings.json` and every agent file you change: same name plus `.bak-models56`.
3. **Smallest step:** the two `modelSettings` entries above. Without them 5.6 runs at `medium`.
4. **Next step:** `model:` and `effort:` per agent, from the table. An agent that comes with a plugin is overwritten by updates: copy it to `%USERPROFILE%\.claude\agents\` first. The copy runs under its plain name, `flagship`, not `workbench-core:flagship`.
5. **Start a new session.** An open one keeps its main model and picks up changed agent files only after a delay (between one minute and half an hour here).
6. **Check.** `/effort` shows `high`. Then give one small task to a changed agent and read its model from the transcript:
   ```
   py -3 tools/lane-cost/lane_cost.py --last 1
   ```
   Expected: one line with cost, turns and `{'claude-opus-5-6': <n>}` (or the version your company allows).
7. **Undo.** Copy the backups back, delete added files, start a new session.

### When a new model comes out
1. Read the vendor's models, price, effort and "what's new" pages. Write down date and link.
2. Collect published cost **and** score per effort level, at least five benchmarks. Average the cost ratio and the points per step. Stop where a step costs more than it brings.
3. Run your own work once: three search questions, two reports from frozen findings, twelve small tickets. Method and judge prompt: [how the routing table is built](../engineering/routing-method.md).
4. Change the pins in one commit, start a new session, and prove the model from the transcript.
5. Delete workarounds written for the old model. Heavy emphasis and repeated steps are no longer needed.

## With GPT / Codex
- `~/.codex/config.toml`: `model = "gpt-6.2-sol"`, `model_reasoning_effort = "high"` (the effort is our starting point, not tested). For subagents `[agents]` with `default_subagent_model` and `default_subagent_reasoning_effort`, or `model` and `model_reasoning_effort` in `.codex/agents/<name>.toml`. Without them a subagent inherits from its parent.
- **A starting point, derived from published numbers and not tested by us:** Luna for reading and extraction, Sol at `high` for planned code and collecting, Astra at `high` for hard builds and checks. Astra gains nothing from `high` to `xhigh` (53.6 both) at 1.56 times the cost. Sol gains 2.3 points from `high` to `xhigh` for 1.18 times the cost and loses at `max`.
- **OpenAI's own words:** `medium` fits most work; `xhigh` "only when your evals show a clear benefit".
- For a second opinion on a hard question, one Claude and one GPT answer, blind to each other, are worth more than two of the same family.
- On the web apps you pick the model in the menu of the message box; plan and workspace decide what is listed.

## Tried and dropped

| Tried | Result | Why dropped |
|---|---|---|
| `max` as a default | +3.2 points for 3.47x on Opus | price |
| `xhigh` for all agents (our rule until 2026-12-22) | under 1 point on Opus 5.6 for 1.5x | the knee moved with 5.6 |
| Fable 5.2 for search, charts, recall (November) | behind Opus 5.6 on the published search, chart and recall tests; 2.2 to 4.1 times its cost at the same level | replaced the day 5.6 was measured |
| Opus 5.5 `high` as report writer | 5.62 against 8.68 | trusted stale findings |
| One model for every agent through the variable | hid every pin | use the agent files |

## Known limits
- Our tests are small: one run per cell. Differences under 0.5 points are ties.
- Published benchmarks change with every harness. Compare inside one source.
- Not tested: `xhigh` for checkers, hours-long tasks, any GPT-6 model.

## Sources
Read 2026-12-22 or 2026-12-23: [models](https://platform.claude.com/docs/en/about-claude/models/overview), [prices](https://platform.claude.com/docs/en/about-claude/pricing), [effort](https://platform.claude.com/docs/en/build-with-claude/effort), [new in Opus 5.6](https://platform.claude.com/docs/en/models/opus-5-6/whats-new-opus-5-6), [new in Sonnet 5.6](https://platform.claude.com/docs/en/models/sonnet-5-6/whats-new-sonnet-5-6), [Claude Code model settings](https://code.claude.com/docs/en/model-config), [subagents](https://code.claude.com/docs/en/sub-agents), [OpenAI prices](https://developers.openai.com/api/docs/pricing), [OpenAI effort](https://developers.openai.com/api/docs/guides/reasoning), [Codex models](https://learn.chatgpt.com/docs/models), [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents). Tests: [model tests](../evidence/model-tests.md), [Haiku 5.5](../evidence/haiku-5-5.md).
