# Deck rules

The company template and its brand guide win over this page.

## The ten rules
1. One message per slide.
2. Main message first: the first two slides say what you want the reader to know or decide.
3. Titles state the conclusion, with a verb or a number ("Wait fell from 9 hours to 4", not "Wait times"). Someone who reads only
   the titles gets the whole argument.
4. Template layouts, theme fonts and theme colours only. Nothing drawn by hand that the layout already has a place for.
5. The layout follows the content: a trend is a chart, a comparison a table, a choice two columns, a place a picture. A deck where
   most slides are a title and bullets has not been designed.
6. Charts and tables stay native, so the reader can open the data. A picture of a chart is a defect.
7. Label the data directly and colour one series or bar, the one the title talks about; the rest is grey.
8. Body text 14 pt or more (18 is better), source lines 10 to 12 pt. When it does not fit, cut words, then split the slide; shrinking comes last.
9. Every number has a source and a date on the slide.
10. One grid, clear margins, contrast of 4.5:1 for text (3:1 from 18 pt), alternative text on every picture, chart and table.

## Targets belong in the chart
When a number is judged against a target or a budget, draw the target as a line in the same chart (`"target": 90` in the outline), and colour the months or items the title talks about.

## No empty halves
A slide whose content stops in the middle looks unfinished; in our blind test that was the most common complaint. In this order: show the point as a chart or
a table instead of three bullets; let the table or chart use the whole area; merge two thin slides; and only then leave the space, because the one sentence there deserves it.

## A shape that works for most decision decks
**A deck that asks for a decision compares the options side by side in one table** (what happens, cost, what it needs, the drawback; the recommended row or column marked), on the second slide or with the ask.
A recommendation without the alternatives beside it does not let the reader decide.
Title (the ask) · the answer with its two or three reasons · the evidence, one slide for each reason · cost · risks and what we do
about them · options side by side · the decision wanted and the dates. Leave out what the reader does not need; do not add an agenda to
eight slides. A deck read before the meeting carries its own explanation; a deck that is presented carries less text and the rest goes in the notes.

## Signs of a generated deck
The same three-card row on every slide · a line under each title · coloured bars along card edges · icons that repeat the label ·
a palette that has nothing to do with the template · titles that all start with "Key" · numbers nobody can trace.

## No brand yet
Fix these before the first slide and write them down: two theme fonts (one is enough; Calibri or Arial render the same everywhere, Aptos is
missing from older Office), one main colour, one accent, a grey, slide size, logo position, tone. `BRAND_SPEC.md` (ui-build) has them when the
project has one. Never invent a logo or a product picture: leave `[LOGO]` in your notes, not on the slide. Legal and disclaimer text is copied word for word.

## Small XML fixes python-pptx has no call for
Do them on the live objects before saving, and render afterwards.
- **A picture placeholder** needs an outline shape (`a:prstGeom`), its own or from its layout. Templates written by a program can lack it, and then
  PowerPoint draws nothing (measured in PowerPoint 16): `pic.auto_shape_type = MSO_SHAPE.RECTANGLE`.
- **Footer and slide number** are not copied from the layout: deep-copy the layout's placeholder element into the slide, empty its `spPr`, give it a
  new id (`add_furniture` in `build_deck.py`).
- **A generic content placeholder** takes a chart or table through `ChartPlaceholder(ph._element, ph._parent).insert_chart(...)`.
- **Setting `text_frame.text` on a formatted placeholder** drops the run's formatting: set `run.text` when the look matters.
- **Alternative text:** `shape._element.xpath(".//p:cNvPr")[0].set("descr", "...")`. `insert_picture` puts the file name there; replace it.
- **Deleting an animated shape** needs the slide's `p:timing` removed too, or PowerPoint offers a repair.
- **Duplicating a slide** is not supported: build a new one from the same layout.
