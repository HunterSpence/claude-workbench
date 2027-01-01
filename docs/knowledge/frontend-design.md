---
title: Web interfaces
topic: output
summary: How we build and review a web UI (frontend, dashboard, page, design system, brand spec, dark mode) with a token plan, twenty rules and a screenshot loop that checks accessibility, overflow and focus at four widths.
when: You build or review a page, a dashboard or an app screen.
status: current
tested: 2026-12-23
evidence: docs/evidence/frontend-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take:
  - plugins/workbench-core/skills/ui-build/
---

# Web interfaces

## In short
- One skill, `ui-build`: find the design system, write a ten-line token plan, build every state, then **screenshot at 375, 768, 1024 and 1440 px in light and dark, check, look, fix, repeat**.
- The loop is the part that earns its place. No design skill wins every comparison we found, and "no skill" sometimes places high.
- For work tools (dashboards, admin pages, ticket and form screens): dense, calm, full width used, no hero.
- The old separate `brand-spec` skill is now a chapter of `ui-build`; the command still works.

## What we do and why

**Published comparisons disagree, so taste skills stay optional.**

| Comparison | What it found |
|---|---|
| [OpenSkillEval](https://arxiv.org/html/2605.23657v1), web design, three scores out of 5 | UI UX Pro Max 4.67 / 4.41 / 4.88; no skill 4.65 / 4.32 / 4.91. "Many publicly popular skills do not consistently outperform base agents" |
| [skills.pub](https://skills.pub/en/blog/claude-code-design-skills-same-brief-tested), one brief, three runs each, one blind person | Median rank of 15 pages: UI UX Pro Max 2, Impeccable 6, Anthropic's `frontend-design` 10, no skill 13. One of the three no-skill pages ranked 3rd |
| [Dewhurst](https://ddewhurst.com/blog/hallmark-vs-impeccable-vs-taste-skill) (the author uses Impeccable) | Impeccable the most original at about $6 a page, Hallmark about $3.60, the plain model about $1 |
| Our own small test, two briefs, two runs each, blind judge, score out of 10 | New `ui-build` 8.1 / 8.0 and 7.5 / 7.3; its old version 5.8 / 5.4 and 7.1 / 7.1; no skill 6.3 / 6.4 and 6.9 / 6.4 ([details](../evidence/frontend-tests.md)) |

**What a program can check, it should.** [axe-core](https://github.com/dequelabs/axe-core) says it finds "on average 57%" of WCAG issues by itself. The rest needs eyes and a keyboard. So the tool reports hard facts,
and the skill still demands that every image is read.

**What changed from the version before:** four widths instead of two; axe runs in dark mode too (a contrast fault that exists only there went unseen before); cut-off text, invisible keyboard focus, endless motion and
console errors are now defects with exit code 1; a token plan comes before code; a section for work tools.

## How it works inside

**The screenshot tool**, `scripts/shoot.mjs` (Node, `playwright-core` driving the installed Edge or Chrome, `axe-core`):

| Check | How |
|---|---|
| Overflow | `document.documentElement.scrollWidth` wider than the window, at each width; it names the first elements that stick out |
| Cut-off text | An element with its own text, `overflow: hidden` and more content than room, without a `title` |
| Accessibility | axe at each width in both schemes, with `target-size` on (24 by 24 px, [WCAG 2.2](https://github.com/w3c/wcag/blob/main/guidelines/sc/22/target-size-minimum.html)); serious and critical are defects |
| Visible focus | Presses Tab up to 40 times; compares outline, shadow, border and background of each control with and without focus |
| Motion | With `prefers-reduced-motion: reduce`, no animation may run without end |
| Privacy | Only localhost and files load. Everything else is blocked by a request filter and again by a proxy that leads nowhere |

It writes one PNG for each view and a `<label>-summary.json`, prints `DEFECT` lines, and ends with 0 (clean), 1 (defects) or 2 (refused).

**The token plan** is ten lines before any code: who uses the screen and for what; 5 to 8 colours by role, each with a dark value; one or two typefaces and 4 or 5 sizes; a 4 px spacing scale; the layout at 1440 and at 375; the one bold
thing. Then one question: would this plan fit any other product? Change what would.

**The twenty rules** are in [the skill](../../plugins/workbench-core/skills/ui-build/SKILL.md) (step 3); colour, type, motion, budgets, work tools and the signs of generic output in its
[playbook](../../plugins/workbench-core/skills/ui-build/references/web-design-playbook.md). They are our synthesis of Anthropic's, OpenAI's and Vercel's published guidance and our own runs. "Avoid purple gradients" is no longer
enough: Anthropic's current skill lists cream pages with a serif and a terracotta accent, near-black with one acid accent, and small all-caps labels as today's defaults. OpenAI's
[frontend guide](https://developers.openai.com/api/docs/guides/frontend-prompt) wants operational tools "quiet, utilitarian, and work-focused" and no cards inside cards.

**The brand interview** (`references/brand-spec.md`) asks one question at a time, at most about thirty, and writes `BRAND_SPEC.md` with locked tokens. Use it for a product whose look is open, not for one page.

## When it fits, when it does not

| Your case | Use |
|---|---|
| Any page you change or review | The loop, always |
| The product has a design system | The loop; the system wins over every rule here |
| A component library such as shadcn/ui | Add [its own skill](https://ui.shadcn.com/docs/skills): it reads `components.json` and knows the right component names |
| A marketing page that must stand out | Try one taste skill from the table below on top, and compare |
| Claude on the web or ChatGPT | The rules and the plan; no screenshot tool, so ask the user for a screenshot |
| Native mobile or desktop UI | The rules carry over; the tool does not |

**Optional extras** (licences read on 2026-12-23 from each repository)

| Skill | Licence | What it adds | Cost and catch |
|---|---|---|---|
| [Impeccable](https://github.com/pbakaus/impeccable) | Apache-2.0 | Critique, polish, layout commands; `npx impeccable detect`, fixed rules without a model | Highest price per page in the Dewhurst test. Fetches a catalog; anonymous telemetry unless `DO_NOT_TRACK=1`; `IMPECCABLE_OFFLINE=1` stops all fetches |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | MIT | Searchable tables of styles, palettes and stack guides | Needs Python; its page says its scripts make no network calls |
| [shadcn/ui skill](https://github.com/shadcn-ui/ui) | MIT | Correct components for a shadcn project | Only for that library; runs its command line tool |
| [Anthropic frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) | Apache-2.0 | One page of taste rules, also as an official plugin | Free of set-up; written for pages with a voice more than for tools |

## Take only this piece
1. **Look at what is there.** A design or UI skill already in use, a design system in the repo? Then you may want the tool only: `scripts/shoot.mjs` and `scripts/package.json`.
2. **Back up** your own skill folder before you replace it.
3. **Copy** `plugins/workbench-core/skills/ui-build/` into your skills folder. In a working folder outside your repo: copy its `scripts/`, then `npm install --ignore-scripts` (two packages, no browser download).
4. **Check:**
   ```
   node test_shoot.mjs
   node shoot.mjs http://localhost:3000/ --out shots --label before --full-page
   ```
   Expected: 13 `PASS` lines; then a list of PNG files, an `a11y` line for each view, and `no defect found in 8 view(s)` or `DEFECT` lines.
5. **Undo:** delete the two folders.

## With GPT / Codex
Same files. Copy the skill to `.agents/skills/ui-build/` and replace `${CLAUDE_SKILL_DIR}` with the folder path. Call it by name: Codex shows the model names, not descriptions, by default. The pinned rules list of step 6 lives in the Claude config folder; point the path at your copy.

## Tried and dropped

| What | Result | Why dropped |
|---|---|---|
| Two widths, axe in light mode only | Missed a contrast fault that exists only in dark mode (now a test) | Four widths, both schemes: about 8 seconds for a page |
| `brand-spec` as its own skill | Used once for a product, listed always | One chapter, loaded when needed |
| Copying a large design skill into the kit | Not done | No steady gain in published tests, and each brings its own fetches and updates |
| Lighthouse in the loop | Not added | Its accessibility score uses axe again; budgets are in the playbook for when speed is the question |

## Known limits
- The screenshot tool reads one address at a time and does not click through a flow. A dark mode switched by a class needs a query parameter that sets it.
- The focus check compares outline, shadow, border, background and underline of the control itself; a focus style drawn by a parent element counts as missing.
- axe does not find everything; test the main flow with the keyboard, and with a screen reader when the audience needs it.
- Our comparison is small: two briefs, one builder model, one judge, images only.
- Behind a sign-in the page must be reachable on localhost with a test account; the tool enters no credentials.

## Sources
Read on 2026-12-23: [OpenSkillEval](https://arxiv.org/html/2605.23657v1), [skills.pub test](https://skills.pub/en/blog/claude-code-design-skills-same-brief-tested), [Dewhurst](https://ddewhurst.com/blog/hallmark-vs-impeccable-vs-taste-skill),
[axe-core](https://github.com/dequelabs/axe-core), [WCAG text on GitHub](https://github.com/w3c/wcag), [Web Vitals](https://web.dev/articles/vitals), [OpenAI frontend guide](https://developers.openai.com/api/docs/guides/frontend-prompt),
[Anthropic frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design), [shadcn skills](https://ui.shadcn.com/docs/skills), [Impeccable](https://github.com/pbakaus/impeccable), [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill).
Our tests: [frontend tests](../evidence/frontend-tests.md).
