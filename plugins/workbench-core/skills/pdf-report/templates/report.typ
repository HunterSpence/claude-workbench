// pdf-report: report.typ, the Typst version of the report template, for a machine where Edge may not run headless.
// Copy it next to your document, replace the part under "content", then: build_pdf.py report.typ --out report.pdf
// It imports no package, so it works offline. Change the values here to match BRAND_SPEC.md.
#let ink = rgb("#17202a")
#let muted = rgb("#56616c")
#let accent = rgb("#0b5cad")
#let alert = rgb("#a63d12")
#let tint = rgb("#eaf1f9")
#let panel-fill = rgb("#f3f4f5")
#let quiet = rgb("#b9c2cb")
#let rule = rgb("#d5dae0")

#let report(title: "", subtitle: "", author: "", date: "", classification: "", lang: "en", paper: "a4", contents: true, body) = {
  set document(title: title, author: author)
  set text(font: ("Segoe UI", "Calibri", "Arial"), size: 10.5pt, fill: ink, lang: lang)
  set par(leading: 0.72em, spacing: 0.95em)
  set page(paper: paper, margin: (x: 18mm, top: 18mm, bottom: 23mm),
    header: if classification != "" { set text(8.5pt, fill: muted); align(right, classification) },
    footer: context { set text(8.5pt, fill: muted); line(length: 100%, stroke: 0.5pt + quiet); v(-0.6em); title; h(1fr); [Page #counter(page).display() of #counter(page).final().first()] })
  show heading: set text(font: ("Segoe UI", "Calibri", "Arial"), weight: 700)
  show heading: set block(sticky: true, above: 1.5em, below: 0.7em)
  show heading.where(level: 1): set text(16pt)
  show heading.where(level: 2): set text(11.5pt)
  show link: it => underline(text(accent, it))
  set table(stroke: (x, y) => (bottom: if y == 0 { 1pt + ink } else { 0.5pt + rule }), inset: (x: 5pt, y: 6pt))
  show table.cell.where(y: 0): set text(9pt, weight: 700)
  show table.cell: set par(justify: false)
  set table.cell(breakable: false)          // a row stays whole; table.header repeats on every page
  show figure: set align(left)
  show figure: set block(above: 1.4em, below: 1.4em)
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.where(kind: table): set block(breakable: true)

  text(9pt, fill: muted)[#(author, date).filter(x => x != "").join(" · ")]
  std.title(text(25pt, weight: 700)[#title])
  if subtitle != "" { text(12.5pt)[#subtitle]; parbreak() }
  if contents { outline(title: [Contents], depth: 2, indent: 1em) }
  body
}

// A plain bar chart that needs no package. rows: (("Label", value), ...); mark: the label to colour.
#let bars(rows, mark: none, unit: "", alt: "") = figure(alt: alt, kind: image, block(width: 100%, {
  let top = calc.max(..rows.map(r => r.at(1)))
  grid(columns: (auto, 1fr), column-gutter: 8pt, row-gutter: 6pt, align: (right + horizon, left + horizon),
    ..rows.map(r => (r.at(0), stack(dir: ltr, spacing: 5pt,
      rect(width: 82% * r.at(1) / top, height: 13pt, fill: if mark == none or r.at(0) == mark { accent } else { quiet }),
      align(horizon)[#r.at(1)#unit]))).flatten())
}))

// Two to four key figures. items: (("what", "84", "Met. Target under 90."), ...); add a fourth value `true` for one that missed its target.
#let facts(..items) = grid(columns: if items.pos().len() == 3 { 3 } else { 2 } * (1fr,), gutter: 8pt,
  ..items.pos().map(i => { let miss = i.len() > 3 and i.at(3); block(width: 100%, fill: panel-fill, radius: 4pt, inset: (x: 16pt, y: 12pt), breakable: false, {
    set par(spacing: 0.6em); text(9.5pt, i.at(0)); parbreak(); text(25pt, weight: 700, fill: if miss { alert } else { ink }, i.at(1)); parbreak(); text(9.5pt, fill: if miss { alert } else { muted }, i.at(2)) }) }))
// Things that belong together; decide: true for the one thing the reader must decide.
#let panel(decide: false, body) = block(width: 100%, radius: 4pt, inset: (x: 16pt, y: 12pt), breakable: false,
  fill: if decide { tint } else { panel-fill }, stroke: if decide { 1pt + accent }, body)

// ---- content: replace everything below ---------------------------------------------------------------------------
#show: report.with(title: "Report title: the main finding", subtitle: "One line on scope", author: "Team", date: "January 2027")

= Summary
Lead with the answer.
#facts(("What was measured", "14", "Met. Target 12."), ("The other measure", "9", "Not met. Target 10.", true))
#panel(decide: true)[*To decide:* the one thing the reader must choose.]

= The evidence
#figure(caption: [What the table shows], table(columns: (1fr, auto, auto), align: (left, right, right),
  table.header([Item], [Before], [After]), [First], [10], [14], [Second], [8], [9]))
#bars((("First", 14), ("Second", 9)), mark: "First", alt: "Bar chart: first 14, second 9")
