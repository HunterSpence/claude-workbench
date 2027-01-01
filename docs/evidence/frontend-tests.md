---
title: Tests behind the web interface skill
topic: output
summary: What we measured for the ui-build skill: seeded faults the screenshot checker finds, and one dashboard page built with the old skill, the new skill and no skill.
status: current
tested: 2026-12-23
applies_to: [claude-code, codex]
data: docs/evidence/data/output-skills.json
---

# Tests behind the web interface skill

Edge 159, `playwright-core` 1.62.1, `axe-core` 4.14.0. All content is invented. "Old" means the skill as shipped up to version 0.3.6. Article: [web interfaces](../knowledge/frontend-design.md).

## 1. Seeded faults: old screenshot tool against new
One page with nine faults put in on purpose, default options, one run each.

| Fault | Old | New |
|---|---|---|
| Pale text in light mode | found | found |
| Pale text in dark mode only | missed | found |
| Image without alternative text | found | found |
| Three 14 px buttons side by side | missed | found |
| Page too wide between 700 and 900 px only | missed | found |
| Text cut off by its own box | missed | found |
| Button without a visible focus | missed | found |
| Endless spin although less motion is asked for | missed | found |
| Console error | counted, "see summary" | found, with its text |
| Exit code | 0 | 1 |

The faults were chosen by the person who wrote the new checks, so this shows that they work, not that they find everything. The first new version printed 33 lines for these nine faults, one for each view; it now prints one line for each fault with the list
of views. The run takes about 8 seconds for eight views.

## 2. One page, three ways
Set-up as in [the deck and report test](deck-and-pdf-tests.md): Claude Sonnet 5.6 builds, two runs for each cell; Claude Opus 5.6 judges images blind (1440 light and dark, 375, and the empty, loading and error states), two rounds. The page skill was not changed after the first brief.
- **Brief 1:** a monitoring page with a chart, a sortable table and a filter. **Brief 2:** a repair desk with a fault list and a report form.

| Task | Old skill | New skill | No skill |
|---|---|---|---|
| Brief 1 | 5.8 / 5.4 | **8.1 / 8.0** | 6.3 / 6.4 |
| Brief 2 | 7.1 / 7.1 | 7.5 / 7.3 | 6.9 / 6.4 |

Every one of the 12 pages passed the new checker with no defect, in all states: a current model gets contrast, overflow and focus right on a small page without help. Mean cost of a run: 0.41 (old), 0.43 (new), 0.25 (none) dollars.

**Verdict:** clearly better on brief 1 (it used the full width, one accent and its own palette, where the others stacked narrow cards), a tie with the old skill on brief 2, where one of the two new pages stretched its form across the whole screen. Against no
skill: better on both briefs, by 0.6 to 1.8 points. Two runs for each cell, so read it as "helps with layout of work screens, not every time". After the test we added a rule on form width; it has not been judged.

Left: old skill, second run. Right: new skill, first run. Brief 1, 1440 px, light.

![Left, three narrow cards stacked in the middle of a wide screen; right, a wide chart beside a cost table, with the branch table below across the full width](img/page-old-new.png)

## What the fixed tests and the runs say together
The checks matter most on pages that grow and change. On a fresh small page the model already passes them; the seeded page shows what slips through later when nobody looks.
