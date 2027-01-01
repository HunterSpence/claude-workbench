---
title: Digest, ponytail measurements (what the coding rules save, and how to deliver them)
domain: _shared
status: active
---
# Ponytail measurements: what the coding rules save, and why the way they arrive decides it

Read this before switching ponytail on or off, before choosing how a build session gets the rules, and when someone asks what
ponytail saves. The article with settings, checks and undo is `docs/knowledge/ponytail.md` in the kit; every round is in
`docs/evidence/ponytail-tests.md`. The rules themselves are the `ponytail` skill. Other token levers:
[[_shared/digests/models-and-tokens]]. The explainer, `workbench-explainer.pdf` in this folder
([[_shared/digests/workbench-explainer]]), shows the older results with charts.

## How much ponytail saves in agent build sessions
Cost of a session as a share of the same session without rules; lower is cheaper. Same twelve small tickets every time.

| Model and effort | Rules in the system prompt plus code map | Hook at the first code read |
|---|---|---|
| Sonnet 5.6 `high` [M1] | 0.76 | 0.85 |
| Opus 5.6 `high` [M1] | 0.73 | 0.91 |
| Fable 5.2 `high` [M2] | 0.50 | 0.66 |
| Opus 5.5 `xhigh` [M3] | 0.36 | 0.62 |
| Sonnet 5.5 `xhigh` [M3] | 0.41 | 0.66 |

- **The 5.6 models over-build less, so there is less to cut.** The rules still pay in build sessions.
- The saving is fewer turns, not shorter text. Completeness stayed near the top of the scale in every arm, so a small loss would
  not show [M1] [M3].
- Agents wrote far fewer test lines. Ask for tests when they matter.

## Rules in the system prompt versus a hook on the first code write
- A hook that waits for the first code **write** kept almost nothing on 5.5: 0.85 on Opus, 0.96 on Sonnet [M3]. By then the agent
  has read, planned and decided. Adding a **read** trigger brought it to the hook column above.
- The code map is a list of what already exists. It cut the cost by a further seventh or so on 5.5 [M3].
- **Delegate build work** to an agent whose file carries the rules. That is the strong form.
- Does an output style holding the ponytail rules save anything? No: it tied or lost against the plugin [M3]. Claude Code sends an
  output style with each request, not as part of the system prompt.
- Level `ultra` tied `full` on cost [M3]; `full` stays the default.

## Where not to use it
- **Single answers:** cost stayed flat or rose a few percent, and about an eighth of explanations lost a point [M4].
- **Explanations, runbooks, documents, reviews, search.**
- Two copies in one agent: the plugin skips agents that carry the text when `PONYTAIL_SUBAGENT_MATCHER` says so.

## What the author publishes (vendor claim, one party)
- Version 5 on Opus 5.5, 39 tasks: 53% less code and 26% lower cost [S1]. 98% of risky logic shipped with a test, 68% without
  the rules [S1].

## Before you trust a saving
Check that the rules arrived in every session, on the work you really do. Our first round used single answers, and some sessions
had silently run without the rules; it said the opposite of the later ones.

## Measurements
- [M1] Delivery arms against no rules on Opus 5.6 and Sonnet 5.6, two blind judges · corpus twelve one-line tickets on a public full-stack web app template · n=one session per ticket and arm · tier R0
- [M2] The same arms on Fable 5.2 at high · corpus the same twelve tickets · n=one session per ticket and arm · tier R0
- [M3] Delivery, level and version arms on Opus 5.5 and Sonnet 5.5 at xhigh, every session checked for the rules · corpus the same twelve tickets · n=a few hundred sessions · tier R0
- [M4] Single answers with tools off, every level against no rules · corpus code, bug fixes, reasoning and explanations · n=about eleven hundred graded answers · tier R0

## Sources
- [S1] ponytail repository README (version 5 benchmark and licence, MIT) · https://github.com/DietrichGebert/ponytail · fetched 2026-12-23
