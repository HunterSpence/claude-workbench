# workbench-kb

A Markdown knowledge base with full-text search and a save skill. Standard library only; git is used when the KB folder is a
repository. Nothing is pushed unless you configure a remote and ask with `--push`.

| Script | What it does |
|---|---|
| `scripts/kb_search.py` | search: one hit per note, `--related` link walks, a "weak match" line when the hits hold few of your words |
| `scripts/kb_index.py` | the index (SQLite FTS5, outside the KB); a refresh re-reads only changed notes, `build --full` all of them |
| `scripts/kb_health.py` | is the KB working: caps, links, every note findable, no credential shapes |
| `scripts/kb_demote.py` | move lines out of an over-cap note, verbatim |
| `scripts/kb_eval.py` | your own known-answer questions, with floors |
| `scripts/kb_facts.py` | facts with one owner note, and texts that must not come back |
| `scripts/save_driver.py` | the mechanical half of the save skill (`skills/save/SKILL.md`) |
| `scripts/said.py` | what you typed since the last save, listed locally for the save to quote. Opt-in: `"save_said": true` or `SAVE_SAID=1` |
| `scripts/contradictions.py` | warns when a saved file repeats a value marked `SUPERSEDED (date): was X, now Y` |

`save_driver.py --post --bg` detaches the reindex and the push; `--pre` reports what they could not do.

Tests: `python -X utf8 -m unittest discover -s plugins/workbench-kb/tests`. Before changing search ranking or speed, run
`tests/bench_search.py --old <scripts of the previous release>`: it compares every answer and times both.
