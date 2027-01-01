---
title: PDF reports
topic: output
summary: How we make and check a PDF report from HTML and print CSS with Edge headless (print-to-pdf, bookmarks, page numbers, tagged), with Typst as the way out, and which silent failures the checker catches.
when: You turn a result into a PDF that people read, print or file.
status: current
tested: 2026-12-23
evidence: docs/evidence/deck-and-pdf-tests.md
applies_to: [claude-code, codex]
take:
  - plugins/workbench-core/skills/pdf-report/
  - plugins/workbench-core/skills/office-render/
---

# PDF reports

## In short
- **HTML plus print CSS through the Edge that is already on the machine.** Nothing to install, tagged PDF, bookmarks, "Page 3 of 8", charts as SVG.
- Never trust Edge's exit code. It can exit 0 with no file, and it **drops whatever is wider than the page without a word**. The checker compares the source text with the PDF text.
- Where a policy switches headless Edge off: **Typst**, one program without an installer, same checker.
- Render every page to an image and look at each one before it leaves.
- **Let the model design the page freely, and give it print rules, a page plan and the checker.** On a brief nobody had tuned for, blind judges put such reports first (8.6 of 10), before our redesigned template (8.0) and before reports made without the skill (6.2).
- The template stays for Markdown, for a series that must look alike, and for a quick report.

## What we do and why

| Tool | Needs | Page numbers in the contents list | Tagged | Licence | Our use |
|---|---|---|---|---|---|
| Edge headless | nothing | no: two builds fill them in | yes | Microsoft product, not shipped | default |
| Typst 0.15.1 | one 52 MB program | yes | yes; exports PDF/UA-1 | Apache-2.0 | fallback |
| Real Word through COM | Office | yes | yes | product | when the reader must edit the file |
| WeasyPrint, Pandoc, LaTeX, Quarto | a download each | yes | varies | BSD, GPL, mixed, MIT | not used: one more thing to get approved |
| PyMuPDF | pip | | | AGPL-3.0 | never in this kit |

Edge wins because it is there. A managed laptop usually has it, the model writes HTML and CSS better than any other layout language, and the same file can be a web page.

## How it works inside

**The command** (`build_pdf.py` runs it):
```
msedge.exe --headless=new --disable-gpu --no-first-run --no-default-browser-check --user-data-dir=<fresh folder>
           --no-pdf-header-footer --generate-pdf-document-outline --print-to-pdf=<out.pdf> file:///<doc.html>
```

| Trap | What the build does |
|---|---|
| With a browser open, Edge hands the job to that process, exits 0 and [writes nothing](https://unstucked.dev/fixes/headless-edge-writes-no-file-without-user-data-dir) | A new `--user-data-dir` for each print |
| The launcher returns before the file exists | Wait for a file that starts with `%PDF-`, ends with `%%EOF` and stopped growing |
| No bookmarks by default | `--generate-pdf-document-outline` |
| `target-counter()` does not work, so a contents list has no numbers | Build once, read the page of each bookmark, write the numbers into fixed-width cells, build again until they settle |
| The bookmark of a two-line heading joins two words ("oneword"); at the very top of a page the first line is written twice | Put the heading's own text back into the bookmark |
| **Content wider than the page is cut off and gone from the file** | `lost_text`: every piece of source text must be in the PDF |
| A cover as tall as the page adds a blank page | Cover height is the page height minus 1 mm |
| Creator and Producer carry the browser's name | Removed after the build |
| The page could call out | A content security policy goes in first: no scripts, no network |

**Page furniture** comes from CSS margin boxes: `@page { @bottom-center { content: "Page " counter(page) " of " counter(pages) } }`. A named page gives a full-bleed cover, or turns one wide
table on its side inside a portrait report (`@page wide { size: A4 landscape }`, `.wide { page: wide }`; tested on Edge 159).

**The checker** (`check_pdf.py`, exit 1 on a defect): page count, blank page, fonts embedded, bookmarks, "Page N of M", contents numbers against the real target page, links, document properties, template
leftovers, tags and language, text over the paper edge, a heading alone at the foot of a page. With the source HTML: lost text, images without a text alternative, repeated table header, table rows cut
by a page break. A last page with four lines or fewer is a note.

**The Typst route.** `plugins/workbench-core/skills/pdf-report/templates/report.typ` holds the same look: title block, contents, header and footer, tables whose header repeats, key figures, panels, a bar chart drawn without a package. `build_pdf.py` on that file
compiles with `--pdf-standard ua-1`; what that standard rejects (a missing document title, an image without `alt`) comes back as a defect. Typst writes tagged files [by default](https://typst.app/docs/guides/accessibility).

**Policy.** The setting is [`HeadlessModeEnabled`](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/headlessmodeenabled) under `SOFTWARE\Policies\Microsoft\Edge`; 0 means off. The build reads it first and
stops with advice instead of opening a window. A [CIS level 2 benchmark](https://www.tenable.com/audits/items/CIS_Microsoft_Intune_for_Edge_v1.0.0_L2.audit:3f98d722855276c3efe886512ec1ec77) recommends switching it off, so expect it on strict machines.

**The look: two ways.**

| | Free design (default) | Page parts |
|---|---|---|
| The model writes | its own HTML and CSS for this document | HTML with ready classes |
| The skill gives | print rules in ten lines of CSS, the page plan, the checker | the same, plus `plugins/workbench-core/skills/pdf-report/templates/report.css` and `parts.html` beside it, a page that shows every part |
| Command | `build_pdf.py report.html --out report.pdf` | the same with `--style report` |
| Blind judges, unseen brief (3 runs, lowest to highest) | **8.6** (8.5 to 8.9) | 8.0 (8.0 to 8.2) |
| Files with a defect | 0 of 3 | 0 of 3 |
| For | a report that has to convince | Markdown, a series, a house look, speed |

The rules both ways share:
- **Plan the pages first.** List what stands on each page and add up the heights (a page has 174 by 256 mm for content; a chart takes about 75, a table row 8). No page but the last may end above two thirds.
- **Say a number once.** Cards, then a table, then a chart of the same figures was the judges' first complaint about our older reports.
- The finding is the title, the decision stands on page 1, and each key figure says against what: "Met. Target under 90."
- **Colour has a job:** one accent for the data and the decision, one warning colour for what missed its target. Tables are hairlines without filled headers. That also survives a black and white printer.
- Flowing text in `@page` margins, never fixed-height boxes with `overflow: hidden`.

What the page parts are: title block, lead, key figures with a status line, a decision box, column and bar charts that the stylesheet draws from the numbers (`--v:84`, no coordinates; the target line runs behind the columns, so it never crosses a number), hairline
table with one marked row, small bars in a table cell, grey panel, action table, sources. One type scale (9, 10.5, 12.5, 16, 25 pt), one spacing grid (4 to 24 pt), and tokens in `:root` for company colour and font.

![Free design: two pages of a supplier comparison with key figures, decision box, timeline, table and cost chart; invented data](../evidence/img/pdf-free-design.png)

**What the skill adds that a picture does not show:** in both of our tests, all seven reports made without it had missing or incomplete bookmarks and the browser's name in the file, and four were not tagged. All 30 made with any version of it were clean
([tests 6 and 7](../evidence/deck-and-pdf-tests.md)).

## When it fits, when it does not

| Your case | Use |
|---|---|
| A report, memo or handout that people read | This |
| The reader must edit it, or the company's Word template is required | `office-docx`, export through Word, then the same `check_pdf.py` |
| Headless Edge is off, Typst is allowed | `plugins/workbench-core/skills/pdf-report/templates/report.typ` |
| Both are blocked | Open the HTML in Edge, Ctrl+P, Save as PDF, headers and footers off |
| It must meet PDF/UA by contract | Typst's export plus [veraPDF or PAC](https://docaccessible.com/guides/tagged-pdf-from-html-chrome-puppeteer-prince) and a person. Tagged is not the same as accessible |
| Merge, split, stamp, fill a form | `pdf_tools.py` in the same skill |
| Hundreds of files on a server | Not tested here |

## Take only this piece
1. **Look at what is there.** If you have a PDF route, run its last output through `check_pdf.py yours.pdf --html source.html`. Two traps are worth testing first: a table that is too wide, and a heading of two lines with a contents list.
2. **Back up** your own skill folder before you replace it.
3. **Copy** `plugins/workbench-core/skills/pdf-report/`, and `office-render/` beside it for the page images. Packages: `pypdf`, `Markdown`, `pypdfium2`, `Pillow`. Without them an HTML file still builds and the missing checks are named.
4. **Check:**
   ```
   py -3 pdf-report/scripts/build_pdf.py report.md --out out/report.pdf --toc --png out/png
   ```
   Expected: `built ...\report.pdf (N pages)`, no `DEFECT` line, exit code 0, N images in `out/png`.
5. **Undo:** delete the folder; `py -3 -m pip uninstall pypdf Markdown` if nothing else uses them.

## With GPT / Codex
Same scripts, same commands. Copy the folder to `.agents/skills/pdf-report/` and replace the two placeholders in `SKILL.md` as in the [deck article](powerpoint-decks.md). The Codex sandbox must be allowed to start `msedge.exe` and to
write a temporary folder; we did not test that.

## Tried and dropped

| What | Result | Why dropped |
|---|---|---|
| `target-counter()` for the contents list | Numbers missing in Edge | Two builds instead |
| `<base href>` for relative images | `#section` links stopped being links inside the document | Paths are made absolute instead |
| Converting Markdown to Typst by script | Not built | A model rewrites the text into the template in one step |
| Our template as the default look | Correct files, but judged below free design twice, before and after a redesign | Kept as the second way |
| Filled blue table headers, striped rows, four small number boxes in a row, underlined title | Judges called the pages heavy and cramped | Removed from the stylesheet |
| WeasyPrint as fallback | Not tested; a good engine by published tests | Also a program to get approved, and Typst adds PDF/UA export |

## Known limits
- The look was judged by two models on images of three reports for each way: a strong sign, not proof. If you have a report look that people like, keep it and take the checker.
- Measured on Edge 155 and 159 on Windows, with documents of up to about ten pages. Local font files and JavaScript charts were not tested.
- `lost_text` needs the source HTML (the build has it). Text hidden on purpose by CSS gives the same line. Pieces shorter than four letters or digits are skipped.
- Tagged and PDF/UA-1 export are not proof of accessibility: no validator was run here.
- Edge adds no sensitivity label; the footer can only say what the policy requires.
- Typst was tested with the template and one page. A program allow-list may block it too.

## Sources
Read on 2026-12-23: [Edge policy HeadlessModeEnabled](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/headlessmodeenabled), [CIS benchmark entry](https://www.tenable.com/audits/items/CIS_Microsoft_Intune_for_Edge_v1.0.0_L2.audit:3f98d722855276c3efe886512ec1ec77),
[the empty-file trap](https://unstucked.dev/fixes/headless-edge-writes-no-file-without-user-data-dir), [Typst accessibility guide](https://typst.app/docs/guides/accessibility), [tagged PDF from HTML](https://docaccessible.com/guides/tagged-pdf-from-html-chrome-puppeteer-prince),
[WeasyPrint first steps](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html). Our tests: [deck and PDF tests](../evidence/deck-and-pdf-tests.md).
