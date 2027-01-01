---
title: PowerPoint decks
topic: output
summary: How we build and check a PowerPoint deck (pptx, slides, presentation) from a company template with python-pptx, native charts, a defect checker and a look at every rendered slide.
when: You make a deck on a company template and people will edit it afterwards.
status: current
tested: 2026-12-23
evidence: docs/evidence/deck-and-pdf-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take:
  - plugins/workbench-core/skills/office-pptx/
  - plugins/workbench-core/skills/office-render/
  - plugins/workbench-biz/skills/branded-deck/
---

# PowerPoint decks

## In short
- Build with **python-pptx on the company template**: native charts and tables in the layout's own placeholders, small XML fixes where the library has no call.
- Run a **checker** on the finished file, **render every slide** (PowerPoint when it is installed, LibreOffice otherwise), look at each image, fix, at most three passes.
- The checker is the piece worth taking first. It works on any `.pptx`, whoever made it. A strong model designs a good deck without any skill; what it misses is what you cannot see in a picture.
- Without a template or without Python: Anthropic's own `pptx` skill (PptxGenJS) is a good second choice, and its licence now allows it.

## What we do and why

| Decision | Reason |
|---|---|
| python-pptx on the template, plus XML patches | In [PPTArena](https://arxiv.org/html/2512.03042v3) the instruction-following score was 0.95 with XML edits only, 2.06 with python-pptx only, 2.36 with both, 2.84 with both and a check-and-fix loop |
| Stop after three passes | Same study: most corrections land by the second pass, later ones level off |
| Check overlap and overflow by program | In [DeskEval-Slides](https://arxiv.org/pdf/2612.31455) (2,236 generated decks) 33.5% had overlaps and 26.5% overflow |
| Every number from the user's material, with a source line | Same study: 211 of 257 decks checked against their sources had a faithfulness violation |
| Template layouts instead of drawn boxes | Same study: "template dependence", its name for a generic look, in 83.8% of decks. The company template at least makes it the right look |
| Render through PowerPoint in the user's session | It is what the reader will see. Microsoft [does not support](https://support.microsoft.com/en-us/visio/considerations-for-server-side-automation-of-office?spid=2525) Office automation from an unattended service, so this is for a signed-in user, not a server |

The version before this one drew bullets and a chart on top of each other when a slide had both, picked a divider layout for ordinary text on some templates, and
found neither. That is why the builder now chooses a layout by its placeholders and the checker reads the finished file instead of the outline.

## How it works inside

**Data flow:** `outline.json` + `template.pptx` -> `build_deck.py` -> `deck.pptx` -> `check_deck.py` -> `render.py` -> PNG files -> somebody looks -> outline fixed -> again.

**Reading the template.** `build_deck.py inventory template.pptx` prints theme fonts and colours, each layout, and each placeholder with idx, type, position and size.

**Choosing a layout.** A slide needs a number of content areas: one for the text plus one for each visual. Among the layouts whose title sits in the top quarter of the
slide, the builder takes the one with exactly that many areas of at least 5% of the slide, then prefers a native chart, table or picture placeholder, then the larger area.
If only one text area exists, it is split: text left, visual right.

**Filling placeholders.** python-pptx has `insert_chart`, `insert_table` and `insert_picture` on the matching placeholder types only. A generic content placeholder takes them
too, by wrapping its element: `ChartPlaceholder(ph._element, ph._parent).insert_chart(kind, data)`.

**Four things the library does not do, and the fix**

| Gap | Fix |
|---|---|
| `insert_picture` [crops to fill](https://python-pptx.readthedocs.io/en/latest/user/placeholders-using.html); a diagram loses its edges | Set the four crops to 0 and scale the picture into the box |
| A picture placeholder without an outline shape, on the slide **and** on its layout, is not drawn at all by PowerPoint 16. Templates written by a program can lack it | `pic.auto_shape_type = MSO_SHAPE.RECTANGLE` |
| Footer and slide number stay behind on the layout | Deep-copy the two placeholders to the slide with a new id |
| `insert_picture` writes the file name as alternative text | Set `descr` on `p:cNvPr` yourself |

**Measuring text without PowerPoint.** The checker resolves each run's real size, weight, font and colour through PowerPoint's chain (run, shape, layout, master, defaults),
loads the installed font file with Pillow, wraps the words, and multiplies the lines by 1.2 times the font size. On 120 random text boxes in six fonts it named the
same 53 overflowing boxes as PowerPoint and no others ([test 1](../evidence/deck-and-pdf-tests.md)).

**Unknown templates.** On the 43 designs that come with Office the builder now makes a deck with a defect on 1; on the first try it was 28, and the old builder failed on all 43 ([test 2](../evidence/deck-and-pdf-tests.md)).
Expect the first-try rate on a template nobody has tested, and let the checker tell you.

**What it reports**

| Level | Rules |
|---|---|
| `DEFECT`, exit 1 | overflow, off_slide, overlap, leftover sample text, empty placeholder, contrast under 4.5:1 (3:1 for large text), a font outside the theme, text under 10 pt, no alternative text, a picture PowerPoint will not draw, no title, a broken package |
| `WARN`, exit 0 | a title that names a topic, repeated title, a picture of a chart or table, text under 14 pt, fixed colours, no source line, too many text-only slides, titles that move between slides, a picture that bleeds over the edge or lies under text, weak contrast in the template's own colours |

**Does the skill make better-looking decks?** Not measurably. On a fair second brief a blind judge gave the old skill 6.8 and 6.5 of 10, the new one 7.0 and 6.9, and the same model without a skill 7.2 and 7.5: a tie with two runs each. What it does change is the file:
all four decks made without the skill, and all four from the old one, had charts or tables without alternative text; none of the new ones did ([test 6](../evidence/deck-and-pdf-tests.md)).

**The ten design rules** are in [`deck-rules.md`](../../plugins/workbench-core/skills/office-pptx/references/deck-rules.md): one message a slide, main message first, titles state the conclusion, template only, layout follows
content, native charts, label the data and colour one series, 14 pt or more, a source for every number, one grid with real contrast.

## When it fits, when it does not

| Your case | Use |
|---|---|
| A template exists, Python is allowed | This |
| Someone else made the deck and you must judge it | `check_deck.py` and the render, nothing else |
| No template, Node is there, a designed look from zero | Anthropic's `pptx` skill |
| A file that must open in every Office version, or heavy XML edits | Add Anthropic's `validate.py --original template.pptx`: it checks against the full Office schemas; ours only checks that parts and ids fit |
| Claude on the web, no scripts | `branded-deck`: a plan with layouts, titles, sources and contrast, then the platform's own file creation |
| The user sits in PowerPoint and wants help there | The [Claude add-in](https://claude.com/docs/office-agents/powerpoint), if the tenant allows it |
| Animations, SmartArt, video | By hand in PowerPoint |

## Take only this piece
1. **Look at what is there.** Do you already have a deck skill? Run your last real deck through step 4 first: if the checker finds nothing, you may need nothing.
2. **Back up** your own skill folder if you plan to replace it. Taking the checker alone needs no replacement.
3. **Copy** `plugins/workbench-core/skills/office-pptx/` and `office-render/` side by side into your skills folder (the first calls the second). For the checker alone:
   `scripts/check_deck.py`; it needs `python-pptx` (which brings Pillow and lxml).
4. **Check:**
   ```
   py -3 office-pptx/scripts/check_deck.py some-deck.pptx
   ```
   Expected: `DEFECT` and `WARN` lines, then `checked 8 slides: 0 defect(s), 2 warning(s). Now render every slide and look.` Then
   `py -3 -m unittest discover -s office-pptx/scripts/tests`: 20 tests, `OK`.
5. **Undo:** delete the two folders. Nothing else is touched.

## With GPT / Codex
The scripts are plain Python and work the same. Copy the skill folder to `.agents/skills/office-pptx/` and replace `${user_config.python}` and `${CLAUDE_SKILL_DIR}` in `SKILL.md` with
`py -3` and the folder path. Codex shows the model skill names, not descriptions, unless told otherwise, so call it by name. In ChatGPT without file access, `branded-deck` works as a prompt. OpenAI's
own slide tooling for Codex has no redistribution licence that we could find, so none of it is here.

## Tried and dropped

| What | Result | Why dropped |
|---|---|---|
| PowerPoint COM to measure text | Same answer as the estimate on 120 boxes | The estimate runs anywhere, without Office |
| Copying Anthropic's validator into this kit | It works on our files | About 1 MB of schemas and 2,300 lines for faults python-pptx does not make; linked instead |
| PptxGenJS as the default | No import of an existing template | A company deck starts from the template |
| Fixed-size title shrinking from a letter-count guess | Wrong for wide fonts | Real font metrics are there anyway |

## Known limits
- The text estimate knows Latin text and installed fonts. A missing font falls back to a rough width; text on a photo, a gradient or behind a transparent picture is not judged.
- Tested on 43 Office designs and three neutral templates, not on a real company template. The first one you use may need a fix in the outline or a named layout.
- A label can touch the target line when a value sits just under the target. Look at the render.
- LibreOffice rendering was not tested for this version; PowerPoint 16 on Windows was. No animations, SmartArt or video.
- The file check is light. For the full Office schemas use Anthropic's validator; it passed all fourteen test decks.

## Sources
Read on 2026-12-23: [PPTArena paper](https://arxiv.org/html/2512.03042v3), [DeskEval-Slides](https://arxiv.org/pdf/2612.31455), [python-pptx on placeholders](https://python-pptx.readthedocs.io/en/latest/user/placeholders-using.html),
[Microsoft on Office automation](https://support.microsoft.com/en-us/visio/considerations-for-server-side-automation-of-office?spid=2525), [Anthropic's pptx skill](https://github.com/anthropics/skills/tree/main/skills/pptx) and its
[licence change of 2026-11-06](https://github.com/anthropics/skills/commit/2c5958ec), [Claude for PowerPoint](https://claude.com/docs/office-agents/powerpoint). Our tests: [deck and PDF tests](../evidence/deck-and-pdf-tests.md).
Rules 1, 2, 4, 6 and 8 follow Anthropic's skill in our own words; no code or text of it is copied here.
