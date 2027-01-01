# Hand work to subagents and pick the model

Automates it: /workbench-core:spawn

## When to use
A task has parts that can run side by side, needs an independent check, or is large enough that exploring it would
fill your context. For a fix or a build with several steps, `/workbench-core:cascade` runs the phases for you. `<KIT>`
is the kit folder (guide 01).

## Steps
1. Pick the persona for the kind of work, not a model. `/agents` lists them: `flagship` (hard build), `implementer` (one
   planned slice), `searcher` (one web question), `breadth` (collect from files, logs, sites), `researcher` (the report),
   `ops-runner`, `security-auditor`, `scout` (read and extract text you hand it), `red-team` (attacks, never decides),
   `green-team` (independent alternative) and `blue-verify` (final check). The kit's profiles turn the built-in
   `Explore` and `Plan` off; where they are on, keep them away from hosts, money and policy: they load none of your rules.
2. Look up the row in `docs/model-routing.md`: the task shape, the persona, the preference order of model and effort,
   what never to use, and the evidence. Setup keeps only models your organisation allows and writes the result to
   `<WB>/state/routing.effective.json` (rebuild it with `py -3 <KIT>/bootstrap/setup.py routing`). `docs/models.md` has the
   other half: what each model is for, what to keep it away from, its price and where to start on effort.
   A persona file says `opus` or `sonnet`, and Claude Code gives it the newest version your organisation allows. The
   built-in `general-purpose` has no definition of its own, so it runs on `CLAUDE_CODE_SUBAGENT_MODEL` when that is set
   (the profiles set it to Sonnet 5.6 on Claude Code 2.1.251 or newer); unset, it inherits your session's model. A persona's
   own `model:` line outranks the variable, as does a model Claude passes for that one call (E36, fetched Oct 2026).
3. Write the prompt the worker will run without your context. Use `/workbench-core:spawn`, whose template holds the
   goal, the files it may touch and those it may not, constraints, what is pre-authorised, the output shape and when to stop.
   Put the STOP rule in it: blocked after honest attempts means stop and report the numbers, never edit the check to pass.
4. Run parallel workers in their own worktrees (`git worktree add`) with disjoint files, three or four at a time.
5. Read each result as a claim, not a fact: ask for evidence per claim, then run a `blue-verify` pass on anything
   irreversible before it lands.

## Verify
- `blue-verify`, `green-team` and `red-team` open each verdict with the model they ran as; compare it with the row's first choice.
- A trial: `claude -p --agent red-team "print your rules"` shows the persona's model line and tool limits.

## Common failures
- **"Model not allowed":** step down the row's preference order. Never retry the same model or route around the restriction.
- **A worker did not know a fact:** a smaller model does not reliably open a file it was only pointed at. Paste the
  constraint into its prompt.
- **A usage-limit error in a fan-out:** stop launching; every later spawn fails the same way.
- **Two workers overwrote each other:** they shared a working tree. One worktree each.
- **`scout` runs an older small model than you expect:** your provider's `haiku` alias may still point at it, so pin the
  provider's id with `ANTHROPIC_DEFAULT_HAIKU_MODEL` (`docs/known-limits.md`). The capability report (guide 02) also says when your Claude Code is below the
  version the vendor recommends for Haiku 5.5; `claude update` brings it up to date.
