---
name: research
description: "Research the web (\"research X\", low, medium, high or extreme research, deep research, should we adopt Y): tiered searcher agents, a report writer and checks, or a decision list. Not for a single fact or a code search."
license: MIT
compatibility: Claude Code with the workbench personas and the built-in WebSearch and WebFetch tools.
when_to_use: "ALWAYS load before answering a vendor, tool or \"should we adopt\" question from memory."
---

# /workbench-core:research: research tiers

The user names the tier; you pick the agents from this table. "Research" with no tier is MEDIUM. Every tier searches
the web; no tier answers from memory. The user's own counts, models or effort win. If your organisation restricts web
access, the built-in tools follow its policy: do not route around a block.

| Tier | Search | Report | Check | For |
|---|---|---|---|---|
| LOW | 1 `searcher` | the searcher's answer, relayed in at most ten lines with links | re-open one cited source yourself | a quick sourced answer |
| MEDIUM | 3 `searcher`, one sub-question each | `researcher` | re-fetch three claims yourself | most research; an answer that feeds a decision |
| HIGH | 5 `searcher` | `researcher` | `red-team` attacks the findings, then `blue-verify` gates | money, legal status, health, or anything hard to undo |
| EXTREME | 10 to 12 lanes at `xhigh` effort, about half `searcher`, half a second model family | two rival decision memos on two model families, then one report | `red-team` and `blue-verify`, both `xhigh`; re-fetch five claims | only when the user says "extreme" |

HIGH buys more angles and two checks, not more effort per searcher.

**Adopt-or-reject questions and "deep research"** run the decision-list mode instead: [references/decision-list.md](references/decision-list.md).

Persona names: the kit's personas spawn as `workbench-core:<name>`. The `searcher` is `workbench-core:searcher` when it
came with the plugin, or plain `searcher` when it sits in your own agents folder.

## Which model runs what
- Each persona's file pins its model and effort; pick the persona. `searcher` may ship on Sonnet 5.6 `high` with a marked
  switch to Opus 5.6 `low` for organisations that allow it: on our three test questions the two tied on quality, and Opus used
  less money and time.
- Pass no `effort` in LOW, MEDIUM or HIGH: on those questions Opus 5.6 `low`, `medium` and `high` scored the same.
- `researcher` writes the report on Opus 5.6 `high` where it is allowed.
- Evidence and limits: the model test results under `docs/evidence/` in the kit repository.
- What a tier cost in our runs (December 2026, API list prices): LOW about $1.50, MEDIUM about $6.50, HIGH about $14
  (estimate: its two checks were not timed). One EXTREME run used 17 agents and about 6.5 million subagent tokens.

## Swaps (safety and rules, not cost)
- Legal, tax, medical or other regulated questions: the report is written by `flagship` citing primary sources, then
  `blue-verify`, at every tier (the REGULATED row in `rules/model-policy.md`).
- A searcher reports a safety refusal: rerun that lane on another model family and say so. A usage-limit
  error for the whole seat: stop launching, as `rules/model-policy.md` says.

## Run it
1. Split the question into the tier's number of sub-questions that do not overlap (for example: primary sources,
   prices and specs, recent changes, evidence against, local-language sources). Write them down before spawning.
2. Spawn every searcher in ONE message so they run in parallel. Each prompt follows the `spawn` skill's template: the
   sub-question, today's date, the return shape, the constraints it needs and its own scratch folder. WebSearch is one budget
   for the whole session, shared by every searcher; the optional search servers in `mcp/README.md` can back a lane.
3. Give the report writer the original question, every searcher's findings verbatim, and the shape the user asked
   for. Tell it to re-open the sources its conclusion rests on: in our tests a writer that trusted the findings recommended a
   sold-out product, and one that re-opened them did not.
4. Run the tier's check, then deliver. MEDIUM and up: a report, delivered as the reports rule in
   `rules/tool-routing.md` says. LOW: the answer inline, with links.

## EXTREME
For a question earlier rounds failed to solve, or one worth the biggest effort. Pass `effort: "xhigh"` on every lane.
1. **Read every earlier round first.** Write one brief: the user's words, the case, what was concluded, what was ruled out and
   why. Look for an assumption all rounds shared, and give that assumption its own lane.
2. **Lanes** (merge or split to fit the question): a census of every primary source, with a query log (string, hits, screened,
   included) and one table row per item, where a cell nobody read says so; registries, foreign-language and unpublished or
   negative results; ideas (routes nobody proposed, each checked, most ruled out with a reason); limits (the most that is safe
   and the best result ever published); local facts (who sells or does it, exact model, live price); real cases, good and bad,
   counted. Send **the deciding question to two model families**, blind to each other.
3. **Two decision memos** from the same findings, one per model family, neither seeing the other. Each ranks the options, gives
   low, likely and high odds, and names the test that would change its mind.
4. `red-team` attacks both, `blue-verify` rules on every split and signs the odds, `flagship` writes the report.
5. Two memos that agree share their inputs: agreement is not proof. Send the shared core to `red-team` first.
6. Say plainly when the honest answer is "not reachable": more effort buys certainty, not a better result.
