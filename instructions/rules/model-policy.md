# Model policy

## Pins live in settings, not here
- `model`, `fallbackModel`, `modelSettings` and the subagent-model variable are user settings
  (`{{WORKBENCH_HOME}}/kit/settings/SETTINGS.md`); a persona names a family (`opus`, `sonnet`) and an
  effort in its frontmatter. Claude Code gives an alias the newest version your organisation allows.
- **Organisation limits win**, then the user's explicit pick: don't "correct" either. Ids and prices:
  the bundled `claude-api` skill, never memory.
- **Effort stops at `high`**, the searcher at `low`; `xhigh` or `max` only when the user names it. An
  agent's `effort:` beats `modelSettings`. Never set `--effort` or `CLAUDE_CODE_EFFORT_LEVEL`.
- **A fallback silently changes who produced a verdict.** `red-team`, `green-team` and
  `blue-verify` open every verdict with `Model: <the id you are running as>`.
- A usage-limit error in a fan-out means STOP launching: every later spawn fails the same way.

## Roles and routing
BLUE = `flagship`, `blue-verify`, `security-auditor`; GREEN = `green-team`; RED = `red-team`
(attacks, never gates); workers = `breadth`, `searcher`, `implementer`, `researcher`, `ops-runner`,
`scout`; `sonnet-max` only on explicit ask. Plugin names: `workbench-core:<name>`.

| Type: shape | Persona | Model, effort |
|---|---|---|
| CODE: planned slice plus its test | implementer | Sonnet high |
| BREADTH: files, sites, tool loops | breadth | Sonnet high |
| READ: digest text handed over | scout | Haiku high |
| BUILD: unshaped or irreversible change | flagship | Opus high |
| GATE: final pass, verify, judge | blue-verify | Opus high |
| SEARCH: web lookup, many sources | searcher | Opus low |
| RESEARCH: multi-source synthesis | researcher | Opus high |
| OPS: run on a machine | ops-runner | Opus high |
| DELIVERABLE: final doc for others | flagship | Opus high |
| SECURITY: vulnerability review | security-auditor | Opus high |
| REGULATED: legal, tax, medical; cite sources | flagship | Opus high |
| RED: attack the builder's work | red-team | Sonnet high |
| GREEN: independent alternative | green-team | Sonnet high |

- Unsure? One row up. On "model not allowed", step down that row's chain in
  `{{WORKBENCH_HOME}}/kit/docs/model-routing.md`; never retry or route around. A `*` row at session
  start runs a fallback: pass its effort on the Agent call.
- A workflow `agent()` takes the same pairs. The final pass of a build/attack/verify run is
  `blue-verify`; fix, build, refactor, migrate: the `cascade` skill, unasked.
- A Fable model only when the user names it: it costs more and loses to the current Opus. For regulated work
  offer it, never route to it.
- A piece that failed its check twice gets another approach or a fresh agent, never more effort.
- Never start a headless `claude -p` or SDK run on a Fable model without the user's go: it can bill
  usage credits without asking.
- Token habits: `{{WORKBENCH_HOME}}/kit/docs/token-diet.md`. Bulk passes nobody waits on: suggest the
  extra skill `batch-review` (half price). Overview: KB note `_shared/digests/models-and-tokens`.
- Record a non-obvious routing pick in the KB's `ops/model-routing-ledger.md`, same session.

## Delegating
Use the `spawn` skill's template; why each line exists: `model-profiles.md`. A worker prompt carries
the priority order, what is pre-authorised, "every X, including later ones", and the **STOP RULE**:
if a gate, test or limit still blocks after honest attempts, stop and report the numbers; never work
around it (renaming, splitting strings, editing a test or its helpers). A worker that changed what
checks it has failed. Never land worker output without a review gate.
