# claude-workbench: map for agents

A public catalog of one person's tested Claude Code setup, for Claude Code, Codex, Claude on the web and ChatGPT: articles, the
tests behind them, skills, agents, hooks, rules and tools. **Nothing here installs itself.** Follow the part that matches your task.

## If a user asks you to use this on their machine
Read the local setup first, propose, change nothing without a yes. **The machine's own customisation wins**, and it does not have to end up like
this kit: what a piece must keep and what may change freely is in `docs/knowledge/make-it-your-own.md`.
1. Follow `UPDATE.md`, step by step. It works for a machine that has an older version of this kit and for one that never had it.
   Its step 2 has one command that compares the whole machine with the catalog (`tools/take.py audit`).
2. Look at what is there before you read what is here: their instructions, rules, skills, agents, hooks, settings, allowed models
   and company rules.
3. Compare topic by topic and show one table: have, better here, adapt, take, skip, each with its reason, gain and cost.
4. Adapt or take only what the user picks, one piece at a time: download by commit, check the SHA-256, back up, show the difference, apply,
   run its check, write it down.
5. Never run `bootstrap/install.py`, `bootstrap/setup.py` or `bootstrap/kit_update.py` on a machine with a setup worth keeping. They
   install the whole kit, for a new machine (`IMPORT.md`).
6. A company policy that blocks something is the end of that step: report it, never work around it.

## Where things are
| You want | Open |
|---|---|
| Everything, one line per piece, grouped by topic | `CATALOG.md` |
| The same for a script: every file with its SHA-256, cost, topic, evidence | `catalog.json` (large: query it with `tools/take.py`, do not read it whole) |
| How a topic works, what we do and why, when it does not fit | `docs/knowledge/<topic>.md` |
| The tests: question, set-up, sample, result, cost, what was wrong with the test | `docs/evidence/`, raw counts in `docs/evidence/data/` |
| How to do one task | `docs/howto/README.md` |
| What is new, what was replaced, what a reader has to do | `CHANGELOG.md` |
| Older update instructions, word for word | `docs/updates/` |
| The same setup for Codex and ChatGPT | `docs/knowledge/claude-and-gpt.md` |
| Skills, agents and hooks that ship as plugins | `plugins/<plugin>/` |
| Skills, notes and fixes outside the plugins | `extras/README.md` |
| Rules and the core instruction file | `instructions/` |
| Settings, explained key by key | `settings/SETTINGS.md` |
| Starting notes for a knowledge base | `kb-template/` |
| Files to copy into a project | `templates/` |
| Licences of what we use or name | `THIRD-PARTY.md` |

Reading order for one topic: its article, first "In short" and "When it fits", then its test page when a number matters. The words
to search for are in the `summary` line of each article: `git grep -i "<word>" -- docs/knowledge`.

## If you change this repository
Run this before every commit. It is what CI runs, takes under two minutes and needs only Python 3.10 or later:
```
py -3 tools/check.py          # Linux and macOS: python3 tools/check.py
py -3 tools/check.py --fix    # first rewrites every generated file, then checks
```
The full suite takes over 20 minutes and needs Node.js; run it before a release, in two halves:
```
py -3 tools/run_suites.py --prepare --only bootstrap
py -3 tools/run_suites.py --prepare --not bootstrap
```
One suite: `py -3 -m unittest discover -s tools -p "test_front.py"`. Skipped tests must be listed in `tools/skips.allow`.

**Generated files: change the source, then run `--fix`.**
| Generated | Source |
|---|---|
| `CATALOG.md`, `catalog.json`, the lists in `docs/knowledge/README.md`, `docs/evidence/README.md`, `docs/howto/README.md` | the files themselves (`tools/build_catalog.py`) |
| `plugins/*/plugin.json`, `extras/codex/agents/*.toml`, `agents/openai.yaml` in a skill | the Claude Code manifest, agent and skill (`tools/build_codex.py`) |
| the tables in `docs/model-routing.md` and the model pages | `settings/model-routing.json`, `settings/model-evidence.json` |
| the pin block in `UPDATE.md` | git (`tools/pin_update.py`, at a release only) |

**Rules**
- One home per fact. A topic lives in its article; every other file links to it.
- A number needs a source or a test page, and a date. Say when a result is one run, a tie or an estimate.
- A new article starts with this header, or the catalog check fails: `title`, `topic`, `summary`, `when`, `status`, `tested`, `evidence`,
  `applies_to`, `take`. The topics are in `tools/build_catalog.py`.
- A new skill: the folder name says the task, the header stays within the open standard where it can
  (`docs/knowledge/claude-and-gpt.md`), and it has a test. How to write one: `docs/AUTHORING.md`.
- This repository is public. No names, addresses, user paths, hosts, client or employer facts, credentials or private texts.
  `tools/scrub_scan.py` finds the common shapes, not all of them.
- Third-party code only with a licence that allows it, its notice kept, and a row in `THIRD-PARTY.md`.
- Files use LF line ends (`.gitattributes`), so that a SHA-256 matches on every system.
- A path, a skill name, a hook name or a settings key that readers may have copied is an interface: when it moves or goes, say so in
  `CHANGELOG.md` with what the reader has to do.
- The version is in eight places; `tools/test_docs.py` fails when they differ.

## Cutting a release
1. `py -3 tools/check.py --fix`, both halves of the full suite, and the changelog entry. Commit.
2. `py -3 tools/pin_update.py`: writes that commit and three SHA-256 values into `UPDATE.md`. Commit.
3. `py -3 tools/pin_update.py --check --release` must print `pin: ok`. Then tag.
