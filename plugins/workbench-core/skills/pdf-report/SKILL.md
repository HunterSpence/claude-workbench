---
name: pdf-report
description: "Build a polished PDF report, memo or handout from HTML or Markdown with Edge, check it, then merge, split, stamp or fill PDFs. Use for \"make a PDF report\", \"merge PDFs\"."
when_to_use: "ALWAYS load before making or changing a PDF."
---

# pdf-report

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

> Python: `${user_config.python}` is the interpreter chosen when the plugin was installed. If it
> appears unreplaced (the skill was copied in without the plugin), use `py -3` on Windows and
> `python3` on Linux, macOS and WSL, never the Microsoft Store `python` stub. When a package below is missing
> and the workbench `config.json` names a `knowledge_python`, each script re-runs itself under that interpreter.

The engine is Microsoft Edge, already on the laptop: HTML and CSS go in, a tagged PDF with real text, embedded fonts, bookmarks
and "Page N of M" comes out. Nothing is downloaded, and the page cannot reach the network. Where headless Edge is switched off, the same
script builds from a Typst file. The loop: **build, read the defects, look at every page, fix the source, rebuild**, at most three rounds.
Setup once: `"${user_config.python}" -m pip install --user -r "${CLAUDE_SKILL_DIR}/requirements.txt"` (pypdf and Markdown; ask before
installing on a managed machine). Without them HTML still builds; each missing package prints one `NOTE:` line naming it.

## Word or HTML?
| The reader needs | Route |
|---|---|
| to edit it, or your organisation's Word template | office-docx, then `render.py --engine office` for the PDF |
| typography, charts, a cover, a contents page, exact page control | this skill (HTML route) |
| a slide handout or a spreadsheet print | export from real Office, then run `check_pdf.py` on it |
Either route ends in the same check.

## 1. Plan before you build
- Lead with the answer on page 1; one idea per section; headings that say the point ("Cost per visit halved by November", not "Costs").
- Every number carries its source and date, in the text, a table note or a footnote. Show a comparison as a table, a trend as a chart, and
  colour only the series the sentence above it talks about.
- **Say it once.** The same numbers as figures, then as a table, then as a chart look like filling, and readers mark it down. A second view must show something new.
- **Plan the pages before you write HTML:** list what stands on each page and add up the heights. An A4 page has 174 by 256 mm for content. Rough heights in mm: title block 45,
  a row of key figures 30, chart with its heading and caption 75, `h2` 16, a table row 8 (two lines 13), a line of text 6, a panel of four lines 40. Aim at 85 to 95% for every page but the last.
  No page may end above two thirds; sections follow one another, and a new page starts only for a part that fills it. When a page is short: take out the break, pull the
  next section up, make the chart taller or the rows more open. Never fill with words, and never with a table of facts that fit in one sentence. The last page may be shorter, but a third of a page looks like a mistake: spread the parts again.
- **Is there a picture that only this content has?** 12 of 40 as filled squares, the dates on a line, the options side by side. Draw one, small, if it says more than the number alone.
- The decision, or the most urgent action, stands on page 1. Actions stand in the order of their dates.

### The default: design it yourself, keep the print rules
Write your own HTML and CSS for this document, without `--style`, and give it the look it deserves: a strong title, a lead sentence, key figures that say against what
("Met. Target under 90."), charts and tables that fit the content. Only these rules are fixed, because Edge or a printer breaks the page without them:
```css
@page { size: A4; margin: 18mm 18mm 22mm; @bottom-left { content: "Report title"; font: 8.5pt "Segoe UI", sans-serif; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8.5pt "Segoe UI", sans-serif; } }  /* a margin box cannot read :root variables */
html { print-color-adjust: exact; } body { margin: 0; font-variant-ligatures: none; hyphens: manual; }
h1, h2, h3 { break-after: avoid; } figure, .card, .panel { break-inside: avoid; } p { orphans: 3; widows: 3; }
thead { display: table-header-group; } tr { break-inside: avoid; }
```
- Real pages, not boxes: let the text flow through `@page` margins; no fixed-height page `div` with `overflow: hidden` (what does not fit is lost) and no page number typed by hand.
- `h1` to `h3` for headings, `<table>` with `<thead>` for tables, numbers right-aligned; every `svg` and `img` with a text alternative (`role="img" aria-label`, `<title>` first).
- Colour with a job: one accent for the data and the decision, one warning colour for what missed its target; it must also read in black and white.
  A word has the colour of its state: "not met" never in the colour of "met". Small text 9 pt or more and dark enough for paper (`#56616c` or darker).
- Decide the page (`A4` or `Letter`), whether it needs a cover and a contents page, and the classification text the footer must show:
  Edge writes no organisational label, so the text has to say it and the user applies the label where the policy asks.
- Colours and fonts: if a `BRAND_SPEC.md` exists, use its colours and font (with the page parts: set `--color-accent`, `--color-tint` and `--font-body` in a `:root` block of your own file). If there is none and
  the look matters, tell the user they can run /workbench-core:brand-spec.
- Charts are plain HTML and CSS or inline SVG: label the target line and, on a scatter, the axis values; colour what is over the limit (see `references/charts-svg.md`; the `diagram` skill's SVG can be embedded). Images are local files or
  `data:` URIs, about 150 to 200 dpi.

### The other way: the kit's page parts
For Markdown input, a series of reports that must look alike, or a quick one. In our blind test the judges (two models) put these pages below freely designed ones and above pages made without this skill.
`templates/parts.html` shows every part once, with its markup; `templates/report.css` draws them (`--style report`). Read `parts.html` first, then take the parts this document needs:

| Part | Use it for |
|---|---|
| `header.title`: `.kicker`, `h1`, `.lead` | page 1: who and when in one small grey line, the finding as the title, then the answer in two sentences |
| `.facts` | two to four key figures, each with a line that says against what: "**Met.** Target under 90." `.miss` colours the one that is not met |
| `.decide` | the one thing the reader must decide, once in the document, on page 1 |
| `.cols`, `.bars` | charts drawn from the numbers alone: you write `--v:84`, not coordinates. `.mark` colours the series the text is about, `<em>` is the target line, `<small>` marks a change |
| `table` with `.num`, `td.bar`, `tr.pick`, `tr.total` | hairlines, no fills; `tr.pick` is the row the text is about; `td.bar` puts a small bar beside a share. A table of two short columns goes into `.two` beside something, not across the page |
| `table.plan` | actions: when, what, who or why |
| `.panel`, `.two` | things that belong together on a soft grey ground; two parts side by side |
| `.sources` | one line at the end: where the figures come from, what was calculated |

- **Colour has two jobs:** the accent marks data and the decision, the alert colour marks a missed target. Headings, tables and panels stay ink and grey, so the page also works in black and white (write "dark columns", not "blue columns").
- **Sizes and spaces come from the tokens** (9, 10.5, 12.5, 16, 25 pt; 4, 8, 12, 16, 24 pt). To settle a page that is a little too short or too full change `--row` (4 to 8 pt) and
  `--chart-h` (38 to 70 mm), on `:root` or on one table or chart, not the type.
- The parts are a start, not a fence: when the content needs one that is not there (a timeline, a scatter), draw it with the same tokens.

## 2. Build
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/build_pdf.py" <in.html|in.md> --out <dir>/<name>.pdf [--page A4|Letter] [--title T] [--toc]
      [--style report|memo|none] [--cover] [--author A] [--subject S] [--png <dir>] [--json]
```
- **Markdown** (needs the Markdown package) is poured into `templates/report.html` with `report.css` (or `memo.css` after it).
  A `---` block at the top may set `title, subtitle, author, date, classification, subject, lang, cover: yes`. `{: .pb }` after a
  heading starts a new page; a `>` quote is a callout (`{: .callout }` after a plain paragraph makes one too); tables, footnotes and fenced code work.
- **HTML** is used as written. `--style report` adds the kit stylesheet underneath your own CSS, which wins. It brings the margins and the footer "Page N of M"; give the
  left side of the footer its text with `@page { @bottom-left { content: "Report title · source" } }`. Without `--style` write the `@page` rule yourself.
- `--toc` builds twice and writes the page numbers into fixed-width cells (`target-counter()` does not work in Edge).
- It prints the result and the preflight defects; exit 0 clean, 1 built with a defect, 2 not built. `--json` prints the report.
- Old PDFs and PNGs of the same name are replaced, never mixed in. Edge runs with a fresh profile and is never started with
  its sandbox off; stray processes are only those of this run.
- **Headless Edge switched off or missing, Typst allowed** (one program, no installer, Apache-2.0): copy `templates/report.typ`, put the content under its
  last comment, and run the same command on it: `build_pdf.py report.typ --out report.pdf --png <dir>`. It compiles as PDF/UA-1, needs no package and
  goes through the same check. Set `TYPST` when the program is not on PATH. It may itself be blocked by an application allow-list.
- Edge refused or missing and no Typst: the message says so. If headless mode is off by policy, the Day-1 headless-Edge check (D23, row `knowledge: browser-cli`; guide 45) shows it, so ask
  through guide 03. Meanwhile tell the user to print by hand: Edge, Ctrl+P, destination Save as PDF, Headers and footers off. Never download a browser.

## 3. Verify (the loop)
1. Build; read the printed defects. For any build: `check_pdf.py <pdf> [--expect-pages N] [--html <source.html>] --json` (exit 1 on a defect).
   It checks page count, blank pages, fonts embedded, bookmarks, "Page N of M", contents numbers, links, creator and producer, template
   leftovers, tags and language, text over the paper edge, a heading alone at the foot of a page, and with `--html` a repeated table header,
   no row cut by a page break, a text alternative for every image, and **text that never reached the PDF** (Edge drops what is wider than the page
   and says nothing). A `LOOK` line names pages with an empty foot
   and a nearly empty last page: fix those too, unless the page is a cover.
2. Render every page: `"${user_config.python}" "${CLAUDE_SKILL_DIR}/../office-render/scripts/render.py" <pdf> --out <dir> --dpi 110`
   (or build with `--png <dir>`). Read **every** PNG: a 6-up contact sheet first, then full pages for tables and charts.
3. Write concrete defects (orphaned heading at a page foot, split table, clipped column, half-empty page, a table header that wraps to three lines, colliding labels,
   footer touching text, low contrast). Fix the HTML, CSS or Markdown, never the PDF. Rebuild, re-read the changed pages.
   Stop when a round finds nothing, at most three rounds. For an important document a fresh subagent reviews the PNGs against
   `references/quality-bar.md` without your build notes.
4. Extraction check: `pdf_tools.py text <pdf> --pages 3` and look for three phrases per section, in reading order.
5. Scrub a copy: `pdf_tools.py scrub <pdf> --out <send-copy> --json`, then `check_pdf.py` on the copy. Say what was and was not checked.

## 4. Other PDFs (`scripts/pdf_tools.py`)
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/pdf_tools.py" info|text|merge|split|rotate|stamp|meta|scrub|fields|fill <pdf> ...
```
- Read: `info` (pages, size, tagged, signed, scripts, attachments, label keys), `text` (per page; names pages with no text layer, which
  need OCR: RapidOCR, optional). A PDF from outside goes through office-render's `hidden_text.py scan` first.
- `merge a b --out x`, `split a --out dir [--ranges 1-3,4]`, `rotate a --out x --degrees 90 [--pages 2]`, `meta a --out x --title T`,
  `stamp a --out x --text DRAFT [--where center|top|bottom]` (Edge draws it). For one page-number series across a pack, build one HTML instead.
- Forms: `fields a` lists names, types and the on-state of each checkbox; `fill a --out x --set name=value` writes a copy
  (`--set agree=yes` ticks a box). Flat forms and signing: `references/forms.md`.
- **Rails, not options:** encrypted files are refused (ask for an unprotected copy); a signed file is refused by every command that writes;
  the input is never edited and `--out` must be another file; nothing here ever draws or applies a signature. For a legal, financial or
  government form: fill a copy, show it to the user, stop, and the user signs it.

## Quality bar (details and the reasons: `references/quality-bar.md`)
Geometry from `@page`; a footer with the title and "Page N of M"; cover on a named page at page height minus 1 mm; body 10 to 11 pt, line height
1.4 to 1.55; headings never stranded (`break-after: avoid`); table rows whole (`tr { break-inside: avoid }`) with `thead { display: table-header-group }`;
at most 7 table columns portrait; charts as labelled SVG with a text alternative; `<html lang>`, a real `<title>`, alt text; Segoe UI, Calibri
or Georgia with a fallback stack (web fonts never load); file under 5 MB for email.

## Limits (say them when they matter)
- Tested on two Edge versions and small documents. UNTESTED: local `@font-face`
  files, JavaScript charts, stamp numbering, PDF/UA validation. A pack that must be accessible needs a person's review.
- Edge doubles the bookmark of a heading at the very top of a page and joins the words around a line break in a long one; the build mends both. More in
  `references/edge-notes.md`.
- `check_pdf.py` does not look for text hidden outside the page; scan inbound files with `hidden_text.py`.
- Tagged is not the same as accessible: PDF/UA needs a validator (veraPDF, PAC) and a person.
- Never PyMuPDF (AGPL-3.0), Jinja2, WeasyPrint, pandoc or Poppler here.
