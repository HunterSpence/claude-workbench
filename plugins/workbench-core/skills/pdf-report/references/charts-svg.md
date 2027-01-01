# Charts in a PDF report

## Columns and bars: write the numbers, not the coordinates
`report.css` draws them (`--style report`); `templates/parts.html` shows both in use. The labels are normal text, so they are searchable and a screen reader reads them.
```html
<figure><h3>Median days to find a leak, by month</h3>
<div class="cols" style="--max:10; --target:5">
<div style="--v:9"><i><b>9</b></i><span>March</span></div>
<div class="mark" style="--v:4"><small>Night readings start, 1 April</small><i><b>4</b></i><span>April</span></div>
<em>Target: 5</em></div></figure>
<div class="bars" style="--max:48"><div class="mark" style="--v:48"><span>House pipe</span><i></i><b>48</b></div></div>
```
- `--max` is the largest value or a little more; the axis starts at 0. `.mark` = the accent colour, for what the text is about; the rest stays grey.
- `<em>` is the target line and its label (columns only); it runs behind the columns, and the number stands inside the top of each column, so nothing collides. `.low` on a column that is too short to hold its number.
- `<small>` marks the moment something changed. `--chart-h` sets the height (38 to 70 mm). Up to 12 columns with short names; more, or long names, are bars.

## Everything else: inline SVG

Inline SVG prints as vector shapes with selectable text, stays sharp at any zoom and needs no script. A canvas or a bitmap chart does not.
A chart that needs JavaScript is outside the default path (it would need `--virtual-time-budget` and a policy that allows scripts).

## Recipe
- `<figure>` around an `<svg viewBox="0 0 500 200" width="100%" role="img" aria-label="...">` with a `<title>` first. The caption
  (`<figcaption>`) says what the reader should see, not what the chart is.
- Set `font-family` on the `<svg>` (it does not inherit the page font in every case) and use text at 8 pt or more once scaled to the page width.
- Label the marks directly (value above a bar, name at the end of a line) so no legend lookup is needed.
- Colour: one accent for the point being made (`#0b5cad`) and grey (`#b9c2cb`) for the rest. Where several series are needed use a colour-blind-safe set (blue,
  orange, teal, grey) with at least 3:1 contrast against the page, and make sure the chart still reads in greyscale (different marker shapes or
  direct labels). Do not use red against green.
- Keep the figure whole across pages (`figure { break-inside: avoid }` is in `report.css`) and give the SVG a fixed `viewBox` height.

## Smallest working chart
```html
<figure>
<svg viewBox="0 0 300 140" width="100%" role="img" aria-label="Tasks closed per quarter" font-family="Segoe UI, Arial, sans-serif">
<title>Tasks closed per quarter</title>
<rect x="30" y="80" width="50" height="50" fill="#0b5cad"/><text x="55" y="72" text-anchor="middle" font-size="12">18</text>
<rect x="110" y="40" width="50" height="90" fill="#0b5cad"/><text x="135" y="32" text-anchor="middle" font-size="12">31</text>
<text x="55" y="134" text-anchor="middle" font-size="11" fill="#5a6672">Q1</text><text x="135" y="134" text-anchor="middle" font-size="11" fill="#5a6672">Q2</text>
</svg>
<figcaption>Figure 1. Closed tasks rose from 18 to 31.</figcaption>
</figure>
```
Markdown passes a block like this through untouched if it has no blank line inside it.

## Where charts come from
- By hand or by script: compute coordinates in Python and write the SVG string (the sample test in `scripts/tests/sample.py` does this).
- The `diagram` skill draws architecture and flow diagrams offline as SVG; embed its SVG file's content directly.
- A plotting library is not part of the kit. If the user already has one, export SVG with text kept as text, not as outlines.

## Check
Build, then read the page PNG at full size: labels must not collide or clip, and the bars or lines must match the numbers in the text.
