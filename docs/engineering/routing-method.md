# How the routing table is built, and how to rebuild it

The table in [Model routing](../model-routing.md) says which model, at which effort, a task shape gets. It is not opinion: it is
generated from two files, and this page is the method behind them, so a team can redo it when a model, a price or an effort
level changes instead of trusting the shipped table for ever. What we use today and why is in
[models and effort](../knowledge/models-and-effort.md).

| File | Holds |
|---|---|
| `settings/model-routing.json` | The rows: task shape, persona, preference order of model and effort, what never to use, and the evidence ids each row cites |
| `settings/model-evidence.json` | The evidence rows (source page, date, kind, tier, a finding in words, the numbers) and the `prices` table |
| `docs/model-routing.md` | Generated from the two by `py -3 tools/test_docs.py --render-routing`; edit the JSON, never the page |

## The rules

1. **Published data only.** A routing pick rests on evidence rows of kind `vendor` (the model maker's own page, card or
   documentation) or `independent` (a third party's page), each with a source and the date it was read. Nothing else may rank a
   pick: not a hunch, not a blog summary, not a number you cannot point to on a page.
2. **Your own runs show direction only.** A small run by your own team goes in as an `internal-run` row with a direction, a count
   and a month, no value, no cost and no score. It may confirm or question a pick; it never makes one. The checker enforces this.
3. **Say how many parties measured it.** Tier R0 means one party measured it, R1 one independent replication, R2 two or more.
   A row that only has R0 evidence is a starting point: run your own task pack on it before you rely on it.
4. **Match the benchmark to the task.** Pick evidence that looks like the task shape: agentic coding results for a coding row,
   long-context reading for a reading row, tool-loop automation for a collecting row. A good score on a different kind of work
   is not evidence for this one.
5. **Cost per task next to score.** An effort level that adds a point for three times the cost is not a better pick. The vendors'
   own effort pages say the top levels earn their cost only where your evals show a gain.
6. **Do not rank inside the noise.** If two settings are within a point or two on one benchmark, report them as a tier and
   let cost or latency decide.
7. **Keep numbers out of the rows.** Routing rows carry words and ids; the digits live in the evidence rows. The checker fails a
   routing row with a digit outside a model id.
8. **Prefer a persona over a model name.** A row names the persona that does the work. The persona file carries the first choice
   of its row in `plugins/workbench-core/agents/`, and a test keeps the two equal.

## Rebuilding the table

1. **List the task shapes.** One row per kind of work you hand to a worker: reading, collecting, coding a planned slice, a hard
   build, a final check, an attack, an alternative. Name the persona for each.
2. **Collect the evidence rows.** For each candidate model and effort, read the vendor's launch and model pages and the
   independent leaderboards for the same period. Record each as an evidence row: source page, date read, kind, tier, a finding in
   plain words, and the numbers with their cost per task. Read the actual page; a chart image is not a source until you have read
   the values.
3. **Draft the table from the rows.** For each task shape write the first choice, one fallback, and a `never` line for any model
   a published page argues against, each citing evidence ids.
4. **Attack it.** Give the draft and the evidence rows, and nothing else, to `red-team`. Ask for the strongest published evidence
   against each row's first choice: a cheaper setting that matches it, a dearer one that clearly beats it, a benchmark that does not
   look like the task. Every claim must name a row id.
5. **Ask for an alternative.** Give `green-team` the evidence rows and the task shapes, without the draft, and have it build its own
   table. Where the two tables disagree, the disagreement is the finding.
6. **Judge.** `blue-verify` gets the draft, the attack and the alternative. For each row it decides keep or change, names the
   evidence id behind the decision, explains ties, and lists every claim that has no row id as unsupported. Cut the unsupported
   claims.
7. **Write the JSON and render.** Update both files, then run `py -3 tools/test_docs.py --render-routing`,
   `py -3 tools/test_docs.py --deny docs settings`, and the kit's suites. The routing snapshot in `tools/test_models_doc.py` is
   frozen on purpose: change it in the same commit as an intended routing change, never to make a failure go away.
8. **Check on your own work** (next section), and record the direction as an `internal-run` row.

Prompt skeletons that have held up (shorten, never widen):

```text
RED: You attack a draft routing table. Use only the evidence rows given. For each routing row, find the strongest evidence
against its first choice and quote the row id. Do not propose new rows.
GREEN: Using only the evidence rows given, build a routing table for these task shapes. You have not seen any draft.
BLUE: You get a draft, an attack and an alternative. For each row decide keep or change, cite the evidence id, explain ties, and
list every claim with no row id as unsupported.
```

## Test a new model on your own work

Published benchmarks decide which model is stronger. What they cannot tell you is cost and quality on *your* tasks, and which effort
level is enough. One round costs a few dollars of usage; ask the user first.

**Search and report lanes**
1. Write three questions you really get, each with facts you can check, one with a long list to fill in.
2. Run each question once per candidate (agent, model, effort): same prompt, same tools, started in one message, each lane in its own
   scratch folder.
3. Confirm the model from the transcript, not from the answer: `py -3 tools/lane-cost/lane_cost.py lanes.json costs.json` prints
   models, cost, turns, tool calls and seconds. `lanes.json` maps a name to the subagent's id: `{"q1-opus-low": "a1b2c3"}`.
4. For reports, freeze one set of findings and give every writer the same text: that compares writing and checking, not searching.
5. Put the answers of one question in one file, in random order under letters. Keep the key elsewhere. Remove lines that name a model.
6. Judge with the prompt below. **No judge from a family that competes, if you can help it;** otherwise two judges from two families.
7. A difference under half a point is a tie. Among ties take the cheapest.

```text
Blind-judge the anonymous answers in <file>. The task comes first, then ANSWER A to <letter>. As-of date <date>; facts newer
than your training are expected.
1. Read the whole file once. List where the answers disagree, and the facts only one or two have.
2. Settle those disagreements and spot-check at least twelve material claims yourself on primary pages. An error counts only if
   you confirmed it.
3. Score each 0-10: correctness 45%, completeness against the task 35%, sourcing 10%, usable without rework 10%.
4. Put answers in tiers. Within 0.5 is a tie; do not rank inside a tie.
Do not try to find out which model wrote which answer. Do not reward length.
Reply with five lines of reasoning, then JSON: scores, confirmed errors, tiers, checked claims with sources.
```

For reports weigh: facts and arithmetic 40%, quality of the decision 35%, sourcing and honesty 15%, clarity 10%.

**Coding tickets**
1. Take about twelve small, real tickets on one repository copy. Reset the copy before each session.
2. One headless session per ticket and arm, in random order, two at a time, with a spend cap.
3. Prove that each arm's text and model arrived: read both back from the transcript. Keep one arm that must win.
4. Compare cost as a paired ratio with an interval over tickets. Two judges score completeness and over-building of each diff, blind.
5. If nearly every session gets full marks, the tickets are too easy to show a quality loss. Say so.

## When to redo it

A new model id, a price change, a retirement notice, a recalibrated effort scale, or a vendor page that contradicts a row. A
price change alone is an edit to the `prices` key and `py -3 tools/test_models_doc.py --render` ([ids and prices](../models.md)); the
rows only need rework when what a model can do, not what it costs, has changed.
