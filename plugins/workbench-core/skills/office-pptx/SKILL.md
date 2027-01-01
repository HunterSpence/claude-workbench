---
name: office-pptx
description: "Build or change a PowerPoint deck (.pptx) on the company template with native charts and tables, check it for overflow, overlap and leftovers, render and look. Use for \"make a deck\", \"turn this into slides\", \"use our template\", \"check this deck\"."
when_to_use: "ALWAYS load before creating or editing a PowerPoint deck, even a small one."
---

# office-pptx

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

> Python: `${user_config.python}` is the interpreter chosen when the plugin was installed. If it
> appears unreplaced (the skill was copied in without the plugin), use `py -3` on Windows and
> `python3` on Linux, macOS and WSL, never the Microsoft Store `python` stub.

The loop: **read the template, write the titles, build, check, render every slide, look, fix.** At most three rounds.
Setup once: `"${user_config.python}" -m pip install --user -r "${CLAUDE_SKILL_DIR}/requirements.txt"`.

## 1. Read the template
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/build_deck.py" inventory template.pptx
```
It lists the theme fonts and colours, every layout with its placeholders (idx, type, place, size) and the sample slides. Note which layout
fits a chart, a table, a picture, two columns. Render the template too when it has sample slides: they show how the company uses it.
- The template must be a `.pptx`; save a `.potx` as `.pptx` in PowerPoint first. Macro files (`.pptm`, `.potm`) are refused.
- No template: ask once whether there is one. If not, the builder uses its own neutral 16:9 starter (`starter_template.py`).

## 2. Write the titles first
One line for each slide, each a conclusion with a verb or a number. Read them in order: they must carry the argument alone. Then decide for each
slide what proves the title (chart, table, picture, two columns, text) and which layout holds it; plain bullets come last. Asking for a decision?
One slide compares the options side by side. Rules and a proven order: `references/deck-rules.md`.
Every number comes from the user's material; keep its source and date for the source line.

## 3. Build
Write the outline as JSON (format: the docstring at the top of `scripts/build_deck.py`) and build:
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/build_deck.py" build outline.json deck.pptx
```
- It picks a layout by its placeholders, puts native charts and tables into them, sets text beside a visual (never on it), copies footer and slide
  number, adds the source line and alternative text, labels the data and greys what `highlight` does not name.
- `LINT` lines are about the outline; `DEFECT` and `WARN` lines come from the checker. Fix the outline, never the file.
- Paths stay inside the outline's folder unless you pass `--allow-outside`.
- Something the outline cannot say: write your own python-pptx script, `from build_deck import add_chart, add_table, add_furniture`, on the same
  template, and use the XML notes in `references/deck-rules.md`. The check and the render are the same.

## 4. Check, render, look
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/check_deck.py" deck.pptx
"${user_config.python}" "${CLAUDE_SKILL_DIR}/../office-render/scripts/render.py" deck.pptx --out render/
```
- The checker finds text overflow, shapes off the slide, overlap, sample text, empty placeholders, weak contrast, foreign fonts, tiny text, missing
  alternative text or titles, pictures PowerPoint will not draw. `DEFECT`: fix all. `WARN` (an empty lower half, a title that only names a topic, no
  source line, a picture of a table): fix it or have a reason.
- The render goes through PowerPoint in the user's session when it is installed (no window opens), else LibreOffice, whose fonts can differ.
- **Read every slide image**, not a sample: the checker cannot tell whether a slide is clear. Ask of each: do I see the point in five seconds? Does the
  picture prove the title? Is a third of the slide empty, or crammed? Do edges line up from slide to slide? Is a word alone on a line?
- Write the defects as a list, fix the outline, rebuild, look again. Most fixes land in the second pass; stop after a round that finds nothing or the third.
  Say what you checked, with which renderer, and what is left.

## Changing an existing deck
Work on a copy. Run the checker on the original first, so you know which defects you inherited. Small text changes: set `run.text`, not
`text_frame.text`, so formatting stays. New slides: from the deck's own layouts. Match the sizes and style already there, and render before and after.

## Before it leaves
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/../office-render/scripts/scrub.py" deck.pptx --out deck-clean.pptx --json
```
writes a copy without hidden slides, comments, author names and the preview image; `--strip-notes` drops speaker notes. The sensitivity label stays.

## Alternatives
Anthropic's `pptx` skill (`anthropics/skills`, Apache-2.0 since November 2026) makes new decks with PptxGenJS and carries a stricter file
validator with the full Office schemas: `validate.py deck.pptx --original template.pptx`. Worth installing when a file must open in every Office version, or when
there is no template and Node is there. The Claude for PowerPoint add-in works inside the app. Neither is needed here.
