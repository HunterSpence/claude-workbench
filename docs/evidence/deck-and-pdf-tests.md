---
title: Tests behind the deck and PDF skills
topic: output
summary: What we measured for PowerPoint decks and PDF reports: text-fit estimate against PowerPoint, 43 Office designs, seeded PDF faults, and blind comparisons of old skill, new skill, free design with rules, and no skill.
status: current
tested: 2026-12-23
applies_to: [claude-code, codex]
data: docs/evidence/data/output-skills.json
---

# Tests behind the deck and PDF skills

Machine: Windows 11, PowerPoint 16 driven without a window, Edge 159, python-pptx 1.0.2, Typst 0.15.1. All content is invented. "Old" means the skill as shipped up to version 0.3.6.
Articles: [PowerPoint decks](../knowledge/powerpoint-decks.md), [PDF reports](../knowledge/pdf-reports.md).

## 1. Does the checker's text-fit estimate agree with PowerPoint?
- **Set-up:** 120 text boxes with random width, height, size (12 to 28 pt), weight and one to four paragraphs, in Calibri, Arial, Segoe UI, Georgia, Times New Roman and Verdana. The checker estimates the height; PowerPoint reports its own (`BoundHeight`).
- **Result:** both call the same 53 boxes too full and the same 67 fine. No miss, no false alarm. Median height error 0; the worst box was 19% off (Calibri, one line more or less).
- **What it does not show:** one font and size for each box, plain Latin text, all fonts installed. On real designs (test 2) two of 420 shapes were still over by PowerPoint's own measure: one in a font this machine does not have, one title at its line-break limit.

## 2. Does the builder cope with templates it has never seen?
- **Question:** which layout does it pick, and does anything overlap or run off, on designs made by others?
- **Set-up:** the same seven slides (title; text with chart; table; line chart; text with table; bar chart; text with picture) on 43 designs that come with Office, converted to `.pptx`. Counted by `check_deck.py`, missing alternative text left out because the old outline had no field for it.

| Builder | Decks with a defect | Overlap | Overflow | Off the slide |
|---|---|---|---|---|
| Old | 43 of 43 | 129 | 56 | 57 |
| New, first try | 28 of 43 | 10 | 21 | 39 |
| New, after the fixes this test led to | 1 of 43 | 1 | 0 | 0 |

- **The middle row** was counted with the checker of that hour, which also raised 46 contrast findings; most were false (it did not see the template's artwork under the text) and that is fixed too. Rows one and three use the same, final checker.
- **Read it with care:** the last row was tuned on these same designs, so it says "handles these", not "handles any". The first try is the fairer guess for an unknown template, and the checker will tell you. We looked at slides 2 and 5 of 30 of the decks.
- **What was wrong with the old one:** a slide with text and a chart got both in the same place, on every design. That is one fault repeated, not 129 separate ones.
- **Fixes it led to:** count the content areas and their types; keep the title where the master has it; leave out vertical layouts; measure capitals as capitals; step towards the background colour on dark designs; report weak contrast that is the template's own as a warning.

Left: old. Right: new, on the kit's neutral starter template. Same outline.

![The old builder prints three bullets across the chart; the new one puts the chart left with the last bar coloured and the text at the right](img/deck-text-over-chart.png)

## 3. False alarms on decks made by designers
We ran the checker on the sample slides of six Office templates and compared two of them (27 slides) with the rendered images. It was right about missing alternative text, slides without a title placeholder,
empty placeholders and 8 pt tables. It was wrong in three ways, now fixed: a picture called invisible that PowerPoint draws (the outline shape sits on the layout), pictures that bleed over the edge on purpose, and labels turned
on their side. One false alarm stays: text behind a picture that is transparent there. The checker cannot see through pictures.

## 4. Faults found by hand while building

| Fault | How it shows | Now |
|---|---|---|
| A picture placeholder with no outline shape (`a:prstGeom`) on the slide or on its layout | PowerPoint draws nothing; the file is valid and other checks pass. Seen with a template made by a program; Office's own templates have it | Builder adds it; checker rule `invisible` |
| A PDF contents list with a heading of two lines | The old build stopped: "heading ... is not in the PDF bookmarks". Edge joins the words at the line break | Fixed and tested |
| A table wider than the page | 28 of 56 cells missing or cut; the old check said clean | `lost_text` |
| A fixed-width box wider than the page | Its right-hand text missing; the old check said clean | `lost_text` |
| A picture's alternative text is its file name | Every check that only asks "is there a text" passes | Counts as missing |

The table below was built with exit code 0. Columns 8 to 14 are gone:

![A PDF page whose table is cut off at the right margin after the seventh column](img/pdf-lost-columns.png)

## 5. A landscape page, balanced headings, Typst
One run each. A landscape named page inside a portrait report: works (595 by 842, 842 by 595, 595 by 842 points). `text-wrap: balance`: works. `report.typ` compiled as PDF/UA-1 at the first try and passed all twelve checks that need no source HTML.
We did not run veraPDF or PAC.

## 6. Does a model make better files with the skill?
- **Question:** same brief, same inputs: old skill, new skill, no skill. Written down before the skills were changed, with the rule: "better" needs more than 0.5 points in both judge rounds and no more machine-found defects.
- **Builder:** Claude Sonnet 5.6, high effort, headless, two runs for each cell. **Judge:** Claude Opus 5.6, blind, sees all page images of one task under random letters, scores message, layout, type, data and finish from 1 to 10; two rounds with a new shuffle.
- **Brief 1:** eight slides and a five-page report on evening opening of libraries, on a neutral template. **Brief 2:** six slides and a four-page report on a bicycle repair team, on another template, written after the last change to the skills.
- The first new version looked no better than the old one on brief 1. The judge's reasons were clear (pages and slides empty below the middle, options never set side by side), so we changed the skills and ran them again. That makes brief 1 a tuning set. **Brief 2 is the fair test.**

Mean score, first round / second round:

| Task | Old skill | New, first version | New, final version | No skill |
|---|---|---|---|---|
| Brief 1, deck | 6.1 / 6.2 | 6.6 / 6.6 | 7.9 / 7.6 | 7.5 / 7.3 |
| Brief 1, report | 6.2 / 6.4 | 7.1 / 7.0 | 8.5 / 8.7 | 8.3 / 8.1 |
| **Brief 2, deck** | 6.8 / 6.5 | | 7.0 / 6.9 | 7.2 / 7.5 |
| **Brief 2, report** | 7.1 / 7.5 | | 7.5 / 7.0 | 8.4 / 8.4 |

(The final version of brief 1 was judged in two extra rounds together with all earlier files; there the old deck got 6.5 / 6.1, the deck without a skill 7.8 / 7.3, the old report 5.8 / 5.8 and the report without a skill 7.6 / 7.8.)

What the machines found, over both briefs:

| Check | Old | New (both versions) | No skill |
|---|---|---|---|
| Decks with a chart or table without alternative text | 4 of 4 | 0 of 6 | 4 of 4 |
| Decks failing Anthropic's validator, or with text over its box in PowerPoint | 0 of 4 | 0 of 6 | 0 of 4 |
| Reports without bookmarks (one had some), and with the browser's name in the properties | 0 of 4 | 0 of 6 | 4 of 4 |
| Reports with an untagged file, or a chart without a text alternative | 0 of 4 | 0 of 6 | 2 of 4 |
| Reports with a page ending above three quarters | 3 of 4 | 2 of 6, none in the final version | 0 of 4 |

Mean cost of a run: decks 0.41 (old), 0.45 (new), 0.32 (none) dollars; reports 0.29, 0.35, 0.25.

**Verdict**
- **Looks, on the fair brief: new against old is a tie** for decks and for reports. The large gain on brief 1 did not carry over.
- **The model without any skill made reports the judge liked better** (by 0.9 and 1.4 points), and decks at least as good. It draws freer pages: bigger figures, tinted cards, more variety.
- **The skill buys what nobody sees in a picture:** alternative text, bookmarks, tags, clean properties, whole table rows, and warning lines for text that Edge dropped. Every file made without it lacked at least the first two or had the browser's name in it.
- For reports this led to test 7, which replaces the PDF rows of this verdict.

**What is weak in this test:** two runs for each cell, one builder, one judge, invented topics, neutral templates. Two runs of the same cell differ by up to 2.2 points, more than most differences between the columns. The judge sees images only.
We looked at every page and slide ourselves and agree with the main complaints.

**Corrected later the same day:** this page first counted a third report without the skill, for a table row cut by a page break. That was a false alarm of the checker (see test 7).

**Changed after brief 2, not judged again:** a target line in charts (missing in both new decks of brief 2, the judge's first complaint), and the line "never show the same numbers twice to fill a page".

## 7. A PDF that looks as good as one made without the skill
- **Question:** test 6 said the skill makes correct files but plainer pages. Can a new template fix that, or is it better to give the model only the print rules and the checker?
- **Arms:** *before* (the skill of test 6), *page parts* (a redesigned stylesheet with a page of parts to copy from), *rules only* (the same build and check scripts and the same planning advice, no template: the model writes its own CSS), *no skill*.
- **Order of work:** the unseen brief and the rule were written first. Then two design rounds on the repair-team report of test 6. Then the arms were frozen and the unseen brief ran once.
  Rule: "at least as good" = not more than 0.3 below no skill over all rounds, and in neither judge more than 0.5 below; "better" = more than 0.5 above with both judges. The default becomes the better of the two new arms without file defects.
- **Builder:** Claude Sonnet 5.6, high effort, headless. **Judges:** Claude Opus 5.6 and Claude Sonnet 5.6, high effort, blind, all files of a round under random letters, new shuffle each round, same marks as in test 6. Numbers of every file and round: [pdf-look.json](data/pdf-look.json).

**What we saw first, side by side.** The pages without the skill were better in six ways: a strong plain title instead of a thin underlined one; large key figures, each with "met" or "not met"; hairline tables instead of filled blue headers
and stripes; a second colour only for what missed its target; a ruled footer with the source on the left; and no number shown twice. Half-empty pages were a smaller part: only one of the two reports with the skill had a page that stops at three quarters.

**Unseen brief** (school lunch supplier for a committee; three pages, a table of twelve rows; three runs an arm, four judge rounds):

| Arm | Mean | Lowest to highest file | Opus judge | Sonnet judge | Files with a defect | Cost of a run |
|---|---|---|---|---|---|---|
| **Rules only** | **8.6** | 8.5 to 8.9 | 8.7 | 8.6 | 0 of 3 | 0.33 dollars |
| Page parts | 8.0 | 8.0 to 8.2 | 8.1 | 8.0 | 0 of 3 | 0.37 |
| Before | 7.4 | 7.1 to 7.8 | 7.4 | 7.5 | 0 of 3 | 0.37 |
| No skill | 6.2 | 6.0 to 6.6 | 6.1 | 6.3 | 3 of 3 | 0.26 |

- **Rules only is first in all four rounds** and better than no skill by the rule (2.4 points). It is also better than page parts by 0.6, more than the spread inside either arm.
- All three files without the skill lack tags and bookmarks and carry the browser's name.
- Where the gap to page parts comes from: the marks for data (8.7 against 7.2). Free pages had a timeline, a scatter of price against taste, a budget line across the bars. Page parts offered a fixed set, and the model stayed inside it.

**Tuning brief** (repair team, two runs an arm, one round for each judge; not a fair test, because we designed on it). The files without the skill and from before are those of test 6, judged again:

| Arm | Round 1 | Round 2 |
|---|---|---|
| Rules only | 8.7 | 8.1 |
| Page parts | 7.7 | 7.9 |
| No skill | 7.0 | 6.6 |
| Before | 6.2 | 6.2 |

**Control of the text we ship.** The skill now holds both ways, rules first and page parts second. No arm had seen that text, so it ran three more times on the supplier brief: 8.0 (7.6 to 8.4) against 8.2 (7.7 to 8.7) for rules only and 6.2 for no skill, 0 of 3 files with a defect.
Shipped and rules only are a tie. By then two lines about charts had been added after reading the judges, so this is a control, not a second unseen test.

Free design, the default now (pages 1 and 2 of a run on the unseen brief, invented data):

![Two report pages: a serif title, three key figures, a decision box, a bar of score weights and a timeline; then a table of twelve suppliers with small score bars and a cost chart with a budget line](img/pdf-free-design.png)

Page parts, the second way, on the same brief:

![Two report pages in one plain style: title, three grey boxes with key figures, a blue decision box, hairline tables with the chosen supplier in blue and failing values in rust red](img/pdf-page-parts.png)

**Faults the test found in our own scripts, all fixed with a test:**

| Fault | How it showed | Now |
|---|---|---|
| The check called a table row "split" when its first word also stood on the page before | A false defect in a correct file, and one wrong number in test 6 | The whole row is looked for on one page first |
| Edge writes only the first line of a two-line heading twice in the bookmark, at the top of a page | The build with a contents list stopped | The build compares with the heading and mends it |
| An example tag inside a CSS comment was read as a heading | The build with a contents list stopped | Comments and style blocks are skipped |

**What is weak in this test:** one builder; two judges from the same company; three runs an arm; invented, tidy facts; every brief is a report with a decision. The judges see images, not how the file prints or reads aloud. The same two files without the skill got 8.4 in test 6 and 7.2 and 6.8 here from the same judge model,
because they stood beside other files: **marks compare only inside one round**. And the order of "before" and "no skill" is not stable: before was a little lower on the repair-team brief and 1.2 points higher on the supplier brief. We looked at every page ourselves and agree with the order. Longer documents, a cover and a company look were not judged.
All builds and judge rounds of this test together: 10.3 dollars at list price.
