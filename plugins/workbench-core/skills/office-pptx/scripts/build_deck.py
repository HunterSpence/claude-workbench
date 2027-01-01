#!/usr/bin/env python3
"""build_deck.py: build a .pptx from a JSON outline with python-pptx, on a template, then check it.

  python build_deck.py inventory <template.pptx>        theme fonts and colours, every layout with its placeholders (idx, type,
                                                        place and size in inches), and the text on the sample slides
  python build_deck.py build <outline.json> <out.pptx> [--allow-outside]   build, then print outline lint and check_deck.py's findings

Outline (JSON):
{
  "template": "brand.pptx",              optional; its sample slides are removed unless "keep_template_slides": true
  "footer": "Q3 review, internal",       optional; slide numbers come with it when the layout has them ("slide_numbers": false: none)
  "slides": [
    {"layout": "Title Slide", "title": "Q3 costs fell 12%", "subtitle": "Platform team", "notes": "Open with the headline."},
    {"title": "Two changes made the difference", "bullets": ["Point", ["sub-point", "sub-point"], "Point"]},
    {"title": "Compute fell most", "table": {"columns": ["Item", "Q2", "Q3"], "rows": [ ["Compute", "12", "9"] ], "highlight": "Compute"},
     "note": "One or two sentences under the table or chart, in line with it", "source": "Source: finance ledger, September"},
    {"title": "Users grew 40% in one month", "bullets": ["What drove it"],
     "chart": {"type": "line", "categories": ["Jan", "Feb"], "series": {"Users": [10, 14]}, "highlight": "Users",
               "number_format": "0", "data_labels": true, "legend": false,
               "target": 12, "target_name": "Target: 12"}, "alt": "Line chart: users rose from 10 to 14"},
    {"title": "One queue feeds both teams", "image": "diagram.png", "alt": "Diagram: one queue, two teams"},
    {"title": "...", "layout": "Quote", "placeholders": {"14": "Text for the placeholder with idx 14"}}
  ]
}
Bullets next to a chart, table or image take a layout with two content areas. Charts and tables go into the layout's own
placeholders where it has them. Layouts are matched by name (case-insensitive); without "layout" one is chosen by its placeholders.
Relative paths resolve against the outline's folder, and image and template paths must stay inside it: `..` escapes, absolute
paths elsewhere, network paths and URLs are refused unless --allow-outside (opening a network path can send Windows credentials
to that server). Without a template the deck uses starter_template.py (16:9, neutral). Long titles shrink (down to 20 pt), then
wrap and push the body down. Horizontal bar charts list the first category at the top. Exit: 0 clean, 1 built with a defect, 2 usage.
"""
import copy
import json
import os
import re
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_AXIS_CROSSES, XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.shapes.placeholder import ChartPlaceholder, PicturePlaceholder, TablePlaceholder
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_deck  # noqa: E402
from starter_template import starter  # noqa: E402

CHARTS = {"bar": XL_CHART_TYPE.BAR_CLUSTERED, "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
          "stacked": XL_CHART_TYPE.COLUMN_STACKED, "line": XL_CHART_TYPE.LINE_MARKERS,
          "pie": XL_CHART_TYPE.PIE, "doughnut": XL_CHART_TYPE.DOUGHNUT}
PH = PP_PLACEHOLDER
TITLE_TYPES = {PH.TITLE, PH.CENTER_TITLE}
TEXT_TYPES = {PH.BODY, PH.OBJECT}
NATIVE = {"chart": {PH.CHART}, "table": {PH.TABLE}, "image": {PH.PICTURE, PH.BITMAP}}
CONTENT = TEXT_TYPES | {PH.CHART, PH.TABLE, PH.PICTURE, PH.BITMAP}
LINT = {"title_chars": 90, "bullets": 6, "bullet_chars": 110, "table_rows": 12}
TITLE_MIN_PT = 20
TITLE_SPACE = Pt(6)
NUMBER = re.compile(r"^[^\w\d]*[\d][\d.,\s]*(?:%|x|k|m|bn|h|min)?$", re.I)


def fit_title(prs, slide, ph):
    """Shrink the title until it fits its box; at the minimum size, grow the box down and move the content below it."""
    facts = check_deck.text_facts(check_deck.Look(prs, slide), ph)
    if facts["vertical"]:
        return
    size = start = facts["runs"][0][1]
    while (need := check_deck.text_facts(check_deck.Look(prs, slide), ph)["need"]) * 12700 > ph.height and size > TITLE_MIN_PT:
        size = max(size - 2, TITLE_MIN_PT)
        for para in ph.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(size)
    if need * 12700 > ph.height:
        ph.left, ph.top, ph.width, ph.height = ph.left, ph.top, ph.width, Emu(int(need * 12700))
    bottom = ph.top + ph.height + TITLE_SPACE
    for other in slide.placeholders:
        if size != start and other.placeholder_format.type in CONTENT | {PH.SUBTITLE} and ph.top <= other.top < bottom \
                and other.left < ph.left + ph.width and ph.left < other.left + other.width:
            end = other.top + other.height
            other.left, other.top, other.width = other.left, bottom, other.width
            other.height = Emu(max(end - bottom, int(prs.slide_height * 0.2)))


URL_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]+:")      # two letters or more, so C:\ is a drive


def inside(base, path, what, allow_outside=False):
    """Full path of `path` (relative to `base`) if it stays inside `base`; network paths and URLs refused."""
    raw = str(path)
    if not allow_outside:
        if raw.startswith(("\\\\", "//")):
            raise SystemExit(f"refusing {what} {raw}: a network path. Copy it next to the outline, or pass --allow-outside.")
        if URL_SCHEME.match(raw):
            raise SystemExit(f"refusing {what} {raw}: a URL. Download it next to the outline first.")
    full = os.path.realpath(raw if os.path.isabs(raw) else os.path.join(base, raw))
    root = os.path.realpath(base)
    if not allow_outside:
        try:
            ok = os.path.commonpath([os.path.normcase(full), os.path.normcase(root)]) == os.path.normcase(root)
        except ValueError:          # another drive
            ok = False
        if not ok:
            raise SystemExit(f"refusing {what} {raw}: it is outside {root}. Copy it in, or pass --allow-outside.")
    return full


def areas(prs, part):
    """The content placeholders of a layout or slide that are big enough to hold content, left to right."""
    page = prs.slide_width * prs.slide_height
    return sorted((ph for ph in part.placeholders if ph.placeholder_format.type in CONTENT
                   and ph.width * ph.height > page * 0.05 and ph.height > prs.slide_height * 0.2), key=lambda ph: (ph.left, ph.top))


def fills(types, visuals, text):
    """True when the text and the visuals take exactly these areas: each visual its native or a generic one, nothing left empty."""
    left = list(types)
    for want in [NATIVE[k] | {PH.OBJECT} for k in visuals] + [TEXT_TYPES] * text:
        hit = next((t for t in left if t in want and t != PH.OBJECT), PH.OBJECT if PH.OBJECT in left and PH.OBJECT in want else None)
        if hit is None:
            return False
        left.remove(hit)
    return not left


def pick_layout(prs, spec):
    layouts = list(prs.slide_layouts)
    if spec.get("layout"):
        for lo in layouts:
            if lo.name.lower() == spec["layout"].lower():
                return lo
        raise SystemExit(f"layout '{spec['layout']}' not in template; have: {[lo.name for lo in layouts]}")
    visuals, text = [k for k in NATIVE if spec.get(k)], spec.get("bullets") is not None

    def title(part):
        return next((ph for ph in part.placeholders if ph.placeholder_format.type in TITLE_TYPES), None)

    if spec.get("subtitle") is not None:
        openers = [lo for lo in layouts if {ph.placeholder_format.type for ph in lo.placeholders} & {PH.CENTER_TITLE, PH.SUBTITLE}]
        if openers:
            return openers[0]
    home, near = title(prs.slide_master), prs.slide_width * 0.05

    def at_home(lo):
        return home is None or all(abs(getattr(title(lo), k) - getattr(home, k)) < near for k in ("left", "top", "width"))

    # a content slide needs its title at the top or where the master has it: under a title in mid-slide (opener, divider) the
    # content would sit on it
    topped = [lo for lo in layouts if (t := title(lo)) is not None and t.placeholder_format.type == PH.TITLE
              and (at_home(lo) or -near < t.top < prs.slide_height * 0.25) and not lo.element.xpath(".//a:bodyPr[starts-with(@vert, 'vert') or @vert='eaVert']")]

    def score(lo):
        slots = areas(prs, lo)
        types = [ph.placeholder_format.type for ph in slots]
        kind = 3 if fills(types, visuals, text) else 2 if not slots and not text else 1 if text and fills(types, [], True) else 0
        return kind, at_home(lo), sum(1 for k in visuals if set(types) & NATIVE[k]), min((ph.width * ph.height for ph in slots), default=0)

    if topped:
        return max(topped, key=score)
    return next((lo for lo in layouts if title(lo) is not None), layouts[0])


def drop_all_slides(prs):
    ids = prs.slides._sldIdLst
    for sld in list(ids):
        prs.part.drop_rel(sld.rId)
        ids.remove(sld)


def free_box(prs, slide):
    """Geometry for content without a placeholder: the space below the title, inside side and bottom margins."""
    W, H = prs.slide_width, prs.slide_height
    title = next((ph for ph in slide.placeholders if ph.placeholder_format.type in TITLE_TYPES), None)
    top = (title.top + title.height if title is not None else int(H * 0.06)) + int(H * 0.03)
    if title is not None and title.top > H / 2:          # a design with its title at the foot of the slide
        return int(W * 0.06), int(H * 0.06), int(W * 0.88), title.top - int(H * 0.09)
    left = title.left if title is not None and 0 < title.left < W * 0.2 else int(W * 0.06)
    return left, top, W - 2 * left, max(int(H * 0.92) - top, int(H * 0.2))


def place(prs, slide, spec):
    """{kind: (placeholder or None, box)} for the text and each visual: native placeholders first, text on the left."""
    big = {ph.placeholder_format.idx for ph in areas(prs, slide.slide_layout)}      # by the layout's sizes: a long title may have squeezed them
    slots = sorted((ph for ph in slide.placeholders if ph.placeholder_format.idx in big), key=lambda ph: (ph.left, ph.top))
    visuals, out = [k for k in NATIVE if spec.get(k)], {}

    def take(kinds, last=False):
        fits = [ph for ph in slots if ph.placeholder_format.type in kinds]
        if fits:
            slots.remove(fits[-1 if last else 0])
            return fits[-1 if last else 0]
        return None

    held = {k: take(NATIVE[k]) for k in visuals}
    text = take(TEXT_TYPES) if spec.get("bullets") is not None else None
    if spec.get("bullets") is not None:
        out["bullets"] = (text, None)
    for k in visuals:
        ph = held[k] if held[k] is not None else take(TEXT_TYPES, last=True)
        if ph is not None:
            out[k] = (ph, (ph.left, ph.top, ph.width, ph.height))
        elif text is not None:            # one text area only: split it, text left, visual right
            x, y, w, h = text.left, text.top, text.width, text.height
            text.left, text.top, text.width, text.height = x, y, Emu(int(w * 0.38)), h
            out[k] = (None, (x + int(w * 0.42), y, int(w * 0.58), h))
        else:
            out[k] = (None, free_box(prs, slide))
    return out


def usable(ph, kind):
    """A generic content placeholder or the matching native one can hold the object; a text placeholder cannot, so it goes."""
    if ph is not None and ph.placeholder_format.type in NATIVE[kind] | {PH.OBJECT}:
        return True
    if ph is not None:
        ph._element.getparent().remove(ph._element)
    return False


def describe(shape, text):
    shape._element.xpath(".//p:cNvPr")[0].set("descr", text)


def fit_body(prs, slide, ph):
    """Bullets set in the template's size can be too much for a narrow area: step down, never under 14 pt."""
    for _ in range(6):
        facts = check_deck.text_facts(check_deck.Look(prs, slide), ph)
        if facts["need"] * 12700 <= ph.height or all(r[1] <= 14 for r in facts["runs"]):
            return
        sizes = iter(max(14, round(r[1] * 0.9)) for r in facts["runs"])
        for para in ph.text_frame.paragraphs:
            for run in para.runs:
                if run.text.strip():
                    run.font.size = Pt(next(sizes))


def fill_bullets(tf, items, level=0):
    for item in items:
        if isinstance(item, list):
            fill_bullets(tf, item, level + 1)
            continue
        p = tf.paragraphs[0] if (len(tf.paragraphs) == 1 and not tf.paragraphs[0].text) else tf.add_paragraph()
        p.text, p.level = str(item), min(level, 4)


def add_table(slide, ph, box, spec, look=None):
    cols, rows = spec["columns"], spec.get("rows", [])
    x, y, w, h = box
    n = len(rows) + 1
    if usable(ph, "table"):
        shape = TablePlaceholder(ph._element, ph._parent).insert_table(n, len(cols))
    else:
        shape = slide.shapes.add_table(n, len(cols), x, y, w, h)
    tbl, size = shape.table, 18 if n <= 5 and len(cols) <= 5 and w > Inches(7) else 16 if n <= 7 else 14 if n <= 10 else 12
    grid = [["" if v is None else str(v) for v in r] + [""] * (len(cols) - len(r)) for r in [cols, *rows]]
    weight = [min(max(max(len(r[c]) for r in grid), 7), 40) for c in range(len(cols))]
    for c, col in enumerate(tbl.columns):
        col.width = Emu(int(w * weight[c] / sum(weight)))
    for r, row in enumerate(grid):
        tbl.rows[r].height = Emu(min(int(h / n), int(Pt(size * 3))))
        for c, val in enumerate(row):
            cell, numeric = tbl.cell(r, c), all(NUMBER.match(g[c]) for g in grid[1:] if g[c]) and any(g[c] for g in grid[1:])
            cell.text, cell.vertical_anchor = val, MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.font.size = None
            for run in para.runs:
                run.font.size = Pt(size)
                run.font.bold = True if r and row[0] == str(spec.get("highlight")) else None
            if numeric:
                para.alignment = PP_ALIGN.RIGHT
    while look and size > 12 and check_deck.table_height(look, shape) * 12700 > h:
        size -= 2
        for cell in tbl.iter_cells():
            for run in cell.text_frame.paragraphs[0].runs:
                run.font.size = Pt(size)
    shape.left, shape.top, shape.width, shape.height = x, y, w, sum(row.height for row in tbl.rows)
    return shape


def target_line(chart):
    """Turn the last series of a column or line chart into a dashed line without markers or labels: the target."""
    area = chart._chartSpace.find(f"{qn('c:chart')}/{qn('c:plotArea')}")
    plot = area.find(qn("c:barChart")) if area.find(qn("c:barChart")) is not None else area.find(qn("c:lineChart"))
    ser = plot.findall(qn("c:ser"))[-1]
    for tag in ("c:invertIfNegative", "c:spPr", "c:marker", "c:dLbls"):
        for old in ser.findall(qn(tag)):
            ser.remove(old)
    ns = f'xmlns:c="{ser.nsmap["c"]}" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    look = parse_xml(f'<c:x {ns}><c:spPr><a:ln w="22225" cap="rnd"><a:solidFill><a:schemeClr val="accent2"/></a:solidFill><a:prstDash val="dash"/></a:ln></c:spPr>'
                     f'<c:marker><c:symbol val="none"/></c:marker><c:dLbls><c:delete val="1"/></c:dLbls></c:x>')
    for i, el in enumerate(list(look)):
        ser.insert(list(ser).index(ser.find(qn("c:tx"))) + 1 + i, el)
    if plot.tag == qn("c:barChart"):           # a second plot on the same two axes
        plot.remove(ser)
        line = parse_xml(f'<c:lineChart {ns}><c:grouping val="standard"/><c:varyColors val="0"/></c:lineChart>')
        line.append(ser)
        for ax in plot.findall(qn("c:axId")):
            line.append(copy.deepcopy(ax))
        plot.addnext(line)


def add_chart(slide, ph, box, spec, dark=False):
    """`dark`: the theme's text colour is light, so a step towards the background makes it darker, not lighter."""
    target = spec.get("target")
    if target is not None:
        if spec.get("type", "column") not in ("column", "line"):
            raise SystemExit("chart target: only for column and line charts")
        spec = {**spec, "series": {**spec["series"], spec.get("target_name") or f"Target: {target}": [target] * len(spec["categories"])}}
    data = CategoryChartData()
    data.categories = spec["categories"]
    values = [v for vs in spec["series"].values() for v in vs if v is not None]
    fmt = spec.get("number_format") or ("#,##0" if values and max(map(abs, values)) >= 1000 else None)
    for name, vs in spec["series"].items():
        data.add_series(name, vs, number_format=fmt)
    kind = CHARTS[spec.get("type", "column")]
    if usable(ph, "chart"):
        shape = ChartPlaceholder(ph._element, ph._parent).insert_chart(kind, data)
        shape.left, shape.top, shape.width, shape.height = box
    else:
        shape = slide.shapes.add_chart(kind, *box, data)
    chart, plot, round_ = shape.chart, shape.chart.plots[0], spec.get("type") in ("pie", "doughnut")
    bars = spec.get("type", "column") in ("bar", "column")
    chart.font.size = Pt(14 if len(spec["categories"]) <= 12 and box[2] > Inches(5) else 12)
    if spec.get("type") == "bar":
        # PowerPoint draws a horizontal bar chart's first category at the bottom. Reverse the category
        # axis so the list reads top-down, and keep the value axis at the bottom (crosses at max category).
        chart.category_axis.reverse_order = True
        vax = chart.value_axis._element        # c:crosses on the value axis: where it meets the category axis
        vax._remove_crosses()
        vax._remove_crossesAt()
        vax._add_crosses(val=XL_AXIS_CROSSES.MAXIMUM)
    if not round_:
        plot.vary_by_categories = False      # one colour per series; colour should mean something
    chart.has_legend = spec.get("legend", len(spec["series"]) > 1 or round_)
    if chart.has_legend:
        chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM if round_ else XL_LEGEND_POSITION.TOP, False
    # label the data directly while there is room; then the value axis and its lines say nothing new
    labels = spec.get("data_labels", round_ or (bars and len(values) - (target is not None) * len(spec["categories"]) <= 12))
    if labels:
        plot.has_data_labels = True
        plot.data_labels.show_value = True
        if fmt:
            plot.data_labels.number_format, plot.data_labels.number_format_is_linked = fmt, False
        if spec.get("type") == "stacked":
            plot.data_labels.position = XL_LABEL_POSITION.CENTER
            plot.data_labels.font.size, plot.data_labels.font.color.theme_color = chart.font.size, MSO_THEME_COLOR.BACKGROUND_1
    elif spec.get("type") == "line" and "data_labels" not in spec and len(spec["series"]) - (target is not None) == 1:
        points = plot.series[0].points
        for i in {0, len(spec["categories"]) - 1}:
            if spec["series"][plot.series[0].name][i] is not None:
                label = points[i].data_label
                label.position = XL_LABEL_POSITION.ABOVE
                label.font.size, label.font.bold = Pt(14), True
    if not round_:
        plot_axis, plot_axis.major_gridlines.format.line.width = chart.value_axis, Pt(0.75)
        plot_axis.major_gridlines.format.line.color.theme_color = MSO_THEME_COLOR.TEXT_1
        plot_axis.major_gridlines.format.line.color.brightness = -0.75 if dark else 0.85
        plot_axis.format.line.fill.background()
        if labels and spec.get("type") != "line":
            plot_axis.has_major_gridlines, plot_axis.visible = False, False
        if spec.get("type") != "line":
            plot.gap_width = 60
    if target is not None:
        target_line(chart)
        plot = chart.plots[0]
    picks = spec.get("highlight")
    if picks is not None:
        picks = {str(p) for p in (picks if isinstance(picks, list) else [picks])}
        names = [str(c) for c in spec["categories"]]
        if unknown := picks - set(names) - set(spec["series"]):
            raise SystemExit(f"chart highlight {sorted(unknown)}: not a category or series of this chart")
        for series in list(plot.series)[:len(spec["series"]) - (target is not None)]:
            if series.name not in picks and not (picks & set(names)):
                paint(series.format, dark, spec.get("type") == "line")
            for i, name in enumerate(names if picks & set(names) and spec.get("type") != "line" else ()):
                if name not in picks:
                    paint(series.points[i].format, dark)
    chart.has_title = bool(spec.get("chart_title"))   # the slide title carries the message by default
    if chart.has_title:
        chart.chart_title.text_frame.text = spec["chart_title"]
    return shape


def paint(fmt, dark, line=False):
    """Grey (a step from the theme's text colour towards the background) for what is not the point of the chart."""
    if not line:
        fmt.fill.solid()
    colour = (fmt.line if line else fmt.fill)
    colour = colour.color if line else colour.fore_color
    colour.theme_color, colour.brightness = MSO_THEME_COLOR.TEXT_1, -0.5 if dark else 0.6


def add_image(slide, ph, box, path):
    from PIL import Image   # Pillow ships with python-pptx
    x, y, w, h = box
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    pw, ph_h = int(iw * scale), int(ih * scale)
    if usable(ph, "image"):
        pic = PicturePlaceholder(ph._element, ph._parent).insert_picture(path)
        pic.crop_left = pic.crop_right = pic.crop_top = pic.crop_bottom = 0        # it crops to fill; a diagram must stay whole
        pic.left, pic.top, pic.width, pic.height = Emu(x + (w - pw) // 2), Emu(y + (h - ph_h) // 2), Emu(pw), Emu(ph_h)
        if not pic._base_placeholder._element.xpath("./p:spPr/a:prstGeom | ./p:spPr/a:custGeom"):
            pic.auto_shape_type = MSO_SHAPE.RECTANGLE      # no outline shape anywhere in the chain: PowerPoint would draw nothing
        return pic
    return slide.shapes.add_picture(path, Emu(x + (w - pw) // 2), Emu(y + (h - ph_h) // 2), Emu(pw), Emu(ph_h))


def add_line(slide, name, x, y, w, h, text, size):
    """A text box in line with the title and the tables: same left edge, the same default insets."""
    shape = slide.shapes.add_textbox(x, y, w, h)
    shape.name = name
    shape.text_frame.word_wrap = True
    shape.text_frame.text = text
    shape.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
    return shape


def add_furniture(slide, footer, numbers):
    """python-pptx leaves the footer and slide number of the layout behind; copy them onto the slide."""
    for ph in slide.slide_layout.placeholders:
        kind = ph.placeholder_format.type
        if (kind == PH.FOOTER and footer) or (kind == PH.SLIDE_NUMBER and numbers):
            el = copy.deepcopy(ph._element)
            el.xpath(".//p:cNvPr")[0].set("id", str(max(int(i) for i in slide.shapes._spTree.xpath("//@id") if i.isdigit()) + 1))
            for part in list(el.spPr) + list(el.xpath("p:txBody/a:lstStyle/*")):
                part.getparent().remove(part)        # place and style keep coming from the layout
            slide.shapes._spTree.append(el)
            if kind == PH.FOOTER:
                slide.placeholders[ph.placeholder_format.idx].text_frame.text = footer


def remove_empty_placeholders(slide):
    for ph in list(slide.placeholders):
        if ph.has_text_frame and not ph.text_frame.text.strip():
            ph.element.getparent().remove(ph.element)


def lint(spec, n):
    w = []
    if len(spec.get("title", "")) > LINT["title_chars"]:
        w.append(f"slide {n}: title longer than {LINT['title_chars']} chars; cut words")
    flat = []
    stack = list(spec.get("bullets") or [])
    while stack:
        b = stack.pop(0)
        stack[:0] = b if isinstance(b, list) else []
        if not isinstance(b, list):
            flat.append(str(b))
    if len(flat) > LINT["bullets"]:
        w.append(f"slide {n}: {len(flat)} bullets (> {LINT['bullets']}); split the slide")
    w += [f"slide {n}: bullet over {LINT['bullet_chars']} chars: '{b[:40]}...'" for b in flat if len(b) > LINT["bullet_chars"]]
    if spec.get("table") and len(spec["table"].get("rows", [])) > LINT["table_rows"]:
        w.append(f"slide {n}: table has more than {LINT['table_rows']} rows; text will be tiny")
    if not spec.get("title"):
        w.append(f"slide {n}: no title (bad for navigation and accessibility)")
    return w


def build(outline, base_dir=".", allow_outside=False):
    path = lambda p, what="image": inside(base_dir, p, what, allow_outside)   # noqa: E731
    if outline.get("template") and not str(outline["template"]).lower().endswith(".pptx"):
        raise SystemExit("template must be a .pptx: save a .potx/.pptm as .pptx in PowerPoint first "
                         "(macro-enabled and legacy files are refused)")
    prs = Presentation(path(outline["template"], "template")) if outline.get("template") else starter()
    if outline.get("template") and not outline.get("keep_template_slides"):
        drop_all_slides(prs)
    warnings = []
    for n, spec in enumerate(outline["slides"], 1):
        slide = prs.slides.add_slide(pick_layout(prs, spec))
        title_ph = next((ph for ph in slide.placeholders if ph.placeholder_format.type in TITLE_TYPES), None)
        if spec.get("title") and title_ph is not None:
            title_ph.text_frame.text = spec["title"]
            fit_title(prs, slide, title_ph)
        elif spec.get("title"):
            warnings.append(f"slide {n}: layout has no title placeholder; title dropped")
        if spec.get("subtitle") is not None:
            sub = next((ph for ph in slide.placeholders if ph.placeholder_format.type in (PH.SUBTITLE, *TEXT_TYPES)), None)
            if sub is not None:
                sub.text_frame.text = spec["subtitle"]
        for idx, text in (spec.get("placeholders") or {}).items():
            ph = next((p for p in slide.placeholders if p.placeholder_format.idx == int(idx)), None)
            if ph is None or not ph.has_text_frame:
                raise SystemExit(f"slide {n}: layout '{slide.slide_layout.name}' has no text placeholder {idx}")
            fill_bullets(ph.text_frame, text if isinstance(text, list) else [text])
        spots = place(prs, slide, spec)
        if "bullets" in spots:
            if spots["bullets"][0] is None:
                raise SystemExit(f"slide {n}: layout '{slide.slide_layout.name}' has no body placeholder for bullets")
            fill_bullets(spots["bullets"][0].text_frame, spec["bullets"])
            fit_body(prs, slide, spots["bullets"][0])
        for kind in [k for k in NATIVE if k in spots]:
            ph, (x, y, w, h) = spots[kind]
            whole = (x, y, w, h)
            if spec.get("source"):
                h -= Inches(0.42)
            if spec.get("note"):
                h -= Inches(0.75)
            if kind == "table":
                shape = add_table(slide, ph, (x, y, w, h), spec["table"], check_deck.Look(prs, slide))
                alt = f"Table: {', '.join(map(str, spec['table']['columns']))}"
            elif kind == "chart":
                shape = add_chart(slide, ph, (x, y, w, h), spec["chart"], sum(check_deck.Look(prs, slide).scheme("tx1")) > 1.5)
                c = spec["chart"]
                alt = (f"{c.get('type', 'column').capitalize()} chart of {', '.join(map(str, c['series']))} "
                       f"for {', '.join(map(str, c['categories']))}. {spec.get('title', '')}")
            else:
                shape, alt = add_image(slide, ph, (x, y, w, h), path(spec["image"])), ""
            describe(shape, spec.get("alt") or alt)
            if spec.get("note"):
                table_h = check_deck.table_height(check_deck.Look(prs, slide), shape) * 12700 if kind == "table" else h
                add_line(slide, "Note", x, int(y + min(table_h, h) + Inches(0.12)), w, Inches(0.6), spec["note"], 14)
            if spec.get("source"):         # at the foot of the content area
                text = spec["source"] if spec["source"].lower().startswith("source") else f"Source: {spec['source']}"
                add_line(slide, "Source", x, whole[1] + whole[3] - Inches(0.32), w, Inches(0.32), text, 11)
        if spec.get("notes"):
            slide.notes_slide.notes_text_frame.text = spec["notes"]
        remove_empty_placeholders(slide)
        opener = title_ph is None or title_ph.placeholder_format.type == PH.CENTER_TITLE
        add_furniture(slide, None if opener else outline.get("footer"), not opener and outline.get("slide_numbers", True))
        warnings += lint(spec, n)
    return prs, warnings


def inventory(prs):
    look = next((check_deck.Look(prs, sl) for sl in prs.slides), None) or check_deck.Look(prs, prs.slides.add_slide(prs.slide_layouts[0]))
    inch = lambda v: f"{v / 914400:.1f}"   # noqa: E731
    yield f"slide {inch(prs.slide_width)} x {inch(prs.slide_height)} in; headings {look.fonts['+mj-lt']}, body {look.fonts['+mn-lt']}"
    yield "colours " + " ".join(f"{k}={v}" for k, v in look.colours.items())
    for i, lo in enumerate(prs.slide_layouts):
        yield f"[{i}] {lo.name}"
        for ph in lo.placeholders:
            kind = str(ph.placeholder_format.type).split(" ")[0]
            yield f"      idx {ph.placeholder_format.idx}: {kind}, at {inch(ph.left)},{inch(ph.top)} size {inch(ph.width)}x{inch(ph.height)}  '{ph.name}'"


def main(argv=None):
    a = list(argv if argv is not None else sys.argv[1:])
    sys.stdout.reconfigure(encoding="utf-8", errors="replace") if hasattr(sys.stdout, "reconfigure") else None
    allow = "--allow-outside" in a
    a = [x for x in a if x != "--allow-outside"]
    if len(a) == 2 and a[0] in ("inventory", "layouts"):
        prs = Presentation(a[1])
        samples = [f"sample slide {n} ({sl.slide_layout.name}): " + " / ".join(sh.text_frame.text[:50] for sh in sl.shapes if sh.has_text_frame and sh.text_frame.text)
                   for n, sl in enumerate(prs.slides, 1)]
        print("\n".join([*inventory(prs), *samples]))
        return 0
    if len(a) == 3 and a[0] == "build":
        with open(a[1], encoding="utf-8") as f:
            outline = json.load(f)
        prs, warnings = build(outline, os.path.dirname(os.path.abspath(a[1])), allow)
        prs.save(a[2])
        print(f"wrote {a[2]} ({len(prs.slides)} slides)")
        for w in warnings:
            print("LINT " + w)
        code = check_deck.main([a[2]])
        print("Next: render it (office-render skill) and look at every slide.")
        return code
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
