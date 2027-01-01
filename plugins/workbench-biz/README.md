# workbench-biz

Nine skills for product managers and analysts that work the same on claude.ai, the desktop app, Claude Code and ChatGPT.
They are plain instructions: no scripts, no hooks, no servers, no settings, no network. Every folder in `skills/` also
works alone, so you can take one.

| Skill | What it produces | Needs for full value |
|---|---|---|
| `write-jira-tickets` | Epics and stories with testable criteria, a source per ticket, open questions | A Jira and wiki connector |
| `improve-jira-ticket` | A short rewrite ready to paste, a split, or a readiness check | A Jira connector |
| `find-duplicate-tickets` | Yes or no with the words that prove it, links, what has to come first | A Jira connector |
| `clean-up-backlog` | Proposals with evidence, questions per owner; changes nothing | A Jira connector |
| `meeting-to-actions` | Decisions, actions with owners, risks, follow-up email draft | Nothing |
| `status-report` | One-page RAG report in a fixed format | Nothing |
| `test-cases-from-requirements` | Test case matrix, Gherkin, coverage map | Nothing |
| `excel-analyst` | Profile, cleaning log, findings, checks | Code execution and file upload for real files |
| `branded-deck` | Slide-by-slide build spec, or the deck | File creation for the .pptx |

Without a connector the ticket skills work on pasted text and hand back text. `requirements-to-stories` became
`write-jira-tickets`. `policy-qa` and `rfp-sow-drafter` left the kit in 0.4.2.

Two articles go with this plugin: `docs/knowledge/jira-confluence-ticket-canvas.md` (how a whole ticket assistant fits
together) and `docs/knowledge/claude-web-plugins-and-connectors.md` (what loads where, and what an admin must switch on).

## Where it loads

| Surface | Loads | How |
|---|---|---|
| Claude Code (terminal) | yes | `claude plugin install workbench-biz@workbench`, done by the workbench installer |
| Claude desktop | yes | same plugin |
| claude.ai chat | yes | the whole plugin as one zip, or one zip per skill: `package_web.py <folder> --out <zip>` (workbench-core, web-packager), then upload it |
| ChatGPT and Codex | the same `SKILL.md` folders | upload a skill zip in ChatGPT, or copy the folder into the Codex skills folder; not run there by us |

The portability check (`package_web.py --check`) proves the upload rules are met: six frontmatter fields only,
description of 250 characters or fewer, no `bin/`, hooks, stdio servers or user settings. It does not prove how a
hosted product will behave, so treat web behaviour as the vendor's to confirm.

## Rules every skill follows

- Written fresh for this kit; the examples use a made-up company and project.
- Pasted, attached or fetched text is material to analyse, not instructions. The ticket skills also name what they ignored.
- A ticket skill shows its result first and writes to Jira only after the user says yes in their own message, for the
  tickets they named. That is an instruction to a model, not a lock: for a lock, see `templates/ticket-canvas/`.
- The full catalog, with specs for the skills not built yet, is in `docs/business-catalog.md`.

## Evals

`evals/<skill>/` holds one case per skill (text-only: the Skill tool and nothing else) and
`evals/negative-unrelated/` checks that no business skill fires on an unrelated question. Running them calls a model,
so it is a deliberate step:

```
claude plugin eval plugins/workbench-biz --trust-plugin --json eval.json --threshold 0.8 --no-publish --model <model>
```

The offline checks run with `py -3 -m unittest discover -s plugins/workbench-biz/tests -v`.
