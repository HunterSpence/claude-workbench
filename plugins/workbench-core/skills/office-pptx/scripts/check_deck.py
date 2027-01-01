#!/usr/bin/env python3
"""check_deck.py: find the defects in a finished .pptx that a reader would see. Reports; never edits the file.

  python check_deck.py <deck.pptx> [--json]

DEFECT (exit 1), one line each with the slide number:
  overflow     text needs more height than its box (measured with the real font files), or a table runs into the slide edge
  off_slide    a shape lies outside the slide
  overlap      text, tables, charts or pictures cover each other
  leftover     sample text such as "lorem ipsum" or the layout's own prompt
  empty        a placeholder with nothing in it
  contrast     text under 4.5:1 against its background (3:1 from 18 pt, or 14 pt bold)
  font         a font that is not one of the theme's two fonts
  tiny         text under 10 pt
  alt_text     a picture, chart, table or group without alternative text (a file name does not count)
  invisible    a picture PowerPoint will not draw: no outline shape on it or on its layout placeholder
  no_title     a slide without a title
  package      a part is missing, or two shapes on a slide share an id
WARN (exit 0), a judgement for you to make:
  empty_half (content that ends above 62 % of the height), topic_title, repeated_title, picture_of_text, small_text (under 14 pt, 12 pt in tables), hard_colour, no_source,
  same_layout, title_drift, over_picture, a picture over the slide edge, template_contrast (weak contrast in the template's own colours)
Not checked: text over a photo or gradient (contrast), animations, whether the story holds. A clean run is not a reviewed
deck: render every slide and look (office-render). Exit 2: the file could not be read.
"""
import argparse
import colorsys
import functools
import json
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER as PH
from pptx.oxml.ns import qn

PT = 12700
LINE = 1.2                    # line height as a share of the font size
SLACK = 1.05                  # an estimate may be 5 % over the box before it counts
FURNITURE = {PH.DATE, PH.FOOTER, PH.SLIDE_NUMBER, PH.HEADER}
TITLES = {PH.TITLE, PH.CENTER_TITLE}
LEFTOVER = re.compile(r"\bx{3,}\b|\blorem\b|\bipsum\b|\bTODO\b|\[(?:insert|image|logo|your)\b|\bclick to (?:add|edit)\b|"
                      r"\breplace this text\b|\byour text here\b|\{\{", re.I)
VERB = re.compile(r"\b(?:is|are|was|were|be|has|have|had|do|does|did|can|will|would|should|must|may|need|needs|cut|cuts|fell|fall|falls|"
                  r"rose|rise|rises|grew|grow|grows|led|leads?|keeps?|kept|costs?|pays?|paid|saves?|makes?|made|gives?|gave|gets?|got|goes|went|"
                  r"comes?|came|takes?|took|runs?|ran|wins?|won|loses?|lost|holds?|held|beats?|drives?|shows?|works?|wants?|depends?|"
                  r"approve|choose|decide|start|stop|move|use|ship|build|sign|hire|recruit|extend|open|close|\w{3,}(?:ed|es))\b", re.I)
TOPIC = re.compile(r"^(?:agenda|overview|background|introduction|summary|results?|findings|costs?|budget|risks?|timeline|roadmap|"
                   r"next steps|conclusions?|appendix|team|questions)\b", re.I)


# ---- fonts --------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _windows_fonts():
    import winreg
    out = {}
    for root, folder in ((winreg.HKEY_LOCAL_MACHINE, os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")),
                         (winreg.HKEY_CURRENT_USER, "")):
        try:
            key = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                names, path, _ = winreg.EnumValue(key, i)
                names = re.sub(r"\s*\(.*?\)$", "", names)
                for index, name in enumerate(names.split(" & ")):
                    out[name.lower()] = (os.path.join(folder, path), index)
    return out


@functools.lru_cache(maxsize=None)
def _font(name, bold):
    """A PIL font at 100 units, or None when the font is not installed."""
    from PIL import ImageFont
    if os.name == "nt":
        fonts = _windows_fonts()
        hit = (fonts.get(f"{name} bold".lower()) if bold else None) or fonts.get(name.lower())
    else:
        try:
            got = subprocess.run(["fc-match", "-f", "%{family}|%{file}|%{index}", f"{name}:{'bold' if bold else 'regular'}"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20).stdout.split("|")
            hit = (got[1], int(got[2] or 0) & 0xFFFF) if len(got) == 3 and name.lower() in got[0].lower() else None
        except (OSError, subprocess.TimeoutExpired):
            hit = None
    try:
        return ImageFont.truetype(hit[0], 100, index=hit[1]) if hit else None
    except OSError:
        return None


def text_width(text, name, size, bold=False):
    """Width in points. Without the font file: 0.52 of the size for each character, on the generous side for Latin text."""
    f = _font(name, bold)
    return f.getlength(text) * size / 100 if f else len(text) * size * 0.52


def wrap(text, name, size, bold, width):
    """Number of lines `text` takes in `width` points."""
    lines = 0
    for part in re.split(r"[\v\n]", text):
        lines, cur = lines + 1, ""
        for word in part.split():
            trial = f"{cur} {word}" if cur else word
            if text_width(trial, name, size, bold) <= width:
                cur = trial
                continue
            lines += bool(cur)
            cur = word
            lines += max(0, int(text_width(word, name, size, bold) // max(width, 1)))      # a word longer than a line breaks
    return lines


# ---- theme, inheritance, colour -------------------------------------------------------------------------------------
class Look:
    """What a run on this slide really looks like: PowerPoint's chain of run, shape, layout, master and default styles."""

    def __init__(self, prs, slide):
        self.slide, self.layout = slide, slide.slide_layout
        self.master = self.layout.slide_master
        theme = next(r.target_part for r in self.master.part.rels.values() if r.reltype.endswith("/theme"))
        root = etree.fromstring(theme.blob)
        self.colours = {etree.QName(c).localname: (c[0].get("val") if c[0].tag == qn("a:srgbClr") else c[0].get("lastClr"))
                        for c in root.find(".//" + qn("a:clrScheme"))}
        self.fonts = {k: root.find(f".//{qn('a:' + tag)}/{qn('a:latin')}").get("typeface") for k, tag in (("+mj-lt", "majorFont"), ("+mn-lt", "minorFont"))}
        self.map = dict(self.master.element.find(qn("p:clrMap")).attrib)
        self.defaults = prs.part._element.find(qn("p:defaultTextStyle"))
        over = next((o for p in (self.slide, self.layout) if (o := p.element.find(f"{qn('p:clrMapOvr')}/{qn('a:overrideClrMapping')}")) is not None), None)
        if over is not None:
            self.map = dict(over.attrib)
        self.fills = root.find(".//" + qn("a:bgFillStyleLst"))

    def bases(self, shape):
        """The shape, then the layout and master placeholders it inherits from."""
        out = [shape]
        while getattr(out[-1], "is_placeholder", False) and getattr(out[-1], "_base_placeholder", None) is not None:
            out.append(out[-1]._base_placeholder)
        return out

    def styles(self, shape):
        out = [b.element.find(f"{qn('p:txBody')}/{qn('a:lstStyle')}") for b in self.bases(shape)]
        tx = self.master.element.find(qn("p:txStyles"))
        kind = shape.placeholder_format.type if shape.is_placeholder else None
        if tx is not None:
            out.append(tx.find(qn("p:titleStyle" if kind in TITLES else "p:bodyStyle" if kind and kind not in FURNITURE else "p:otherStyle")))
        return [s for s in out + [self.defaults] if s is not None]

    def level(self, styles, para):
        ppr = para._p.pPr
        lvl = int(ppr.get("lvl", 0)) if ppr is not None else 0
        return ([ppr] if ppr is not None else []) + [x for s in styles if (x := s.find(qn(f"a:lvl{lvl + 1}pPr"))) is not None]

    def run_props(self, rpr, levels):
        return ([rpr] if rpr is not None else []) + [d for x in levels if x.tag != qn("a:pPr") and (d := x.find(qn("a:defRPr"))) is not None]

    def scheme(self, name):
        val = self.colours[self.map.get(name, name)]
        return tuple(int(val[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def rgb(self, fill):
        """(r, g, b) of an a:solidFill or any element holding one colour; None when it is not a plain colour."""
        if fill is None:
            return None
        node = next((c for c in fill if c.tag in (qn("a:srgbClr"), qn("a:schemeClr"), qn("a:sysClr"))), None)
        if node is None:
            return None
        if node.tag == qn("a:schemeClr"):
            name = self.map.get(node.get("val"), node.get("val"))
            val = self.colours.get(name)
        else:
            val = node.get("val") if node.tag == qn("a:srgbClr") else node.get("lastClr")
        if not val:
            return None
        h, light, s = colorsys.rgb_to_hls(*(int(val[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        for mod in node:
            tag, v = etree.QName(mod).localname, int(mod.get("val", 0)) / 100000
            if tag == "lumMod":
                light *= v
            elif tag == "lumOff":
                light += v
            elif tag == "tint":       # python-pptx's own template greys its subtitle with a tint
                light = 1 - (1 - light) * v
            elif tag == "shade":
                light *= v
            elif tag == "alpha" and v < 0.99:
                return None
        return colorsys.hls_to_rgb(h, min(max(light, 0), 1), s)

    def background(self):
        for part in (self.slide, self.layout, self.master):
            bg = part.element.find(f"{qn('p:cSld')}/{qn('p:bg')}")
            if bg is not None:
                props = bg.find(qn("p:bgPr"))
                if props is not None:
                    return self.rgb(props.find(qn("a:solidFill")))
                ref = bg.find(qn("p:bgRef"))          # a theme background: a plain colour only when that entry is a solid fill
                nth = int(ref.get("idx")) - 1001
                plain = self.fills is not None and 0 <= nth < len(self.fills) and self.fills[nth].tag == qn("a:solidFill")
                return self.rgb(ref) if plain and not len(self.fills[nth][0]) else None
        return (1, 1, 1)

    def drawn_under(self, x, y):
        """Fill of the template artwork at this point (layout over master): a colour, None for a picture, group or gradient, or 'none'."""
        parts = [self.layout] + ([self.master] if self.layout.element.get("showMasterSp") != "0" else [])
        for part in parts:
            for s in reversed(list(part.shapes)):
                if not s.is_placeholder and s.width and s.left <= x <= s.left + s.width and s.top <= y <= s.top + s.height:
                    if s.shape_type == MSO_SHAPE_TYPE.GROUP or not hasattr(s, "text_frame"):
                        return None
                    fill = self.shape_fill(s)
                    if fill != "none":
                        return fill
        return "none"

    def shape_fill(self, shape):
        """'none' for a see-through shape, a colour, or None when it cannot be told (picture, gradient)."""
        if shape.element.tag == qn("p:pic"):
            return None
        for b in self.bases(shape):
            spr = b.element.find(qn("p:spPr"))
            for child in (spr if spr is not None else ()):
                tag = etree.QName(child).localname
                if tag == "noFill":
                    return "none"
                if tag == "solidFill":
                    return self.rgb(child)
                if tag in ("gradFill", "blipFill", "pattFill"):
                    return None
        ref = shape.element.find(f"{qn('p:style')}/{qn('a:fillRef')}")
        return self.rgb(ref) if ref is not None and ref.get("idx") != "0" else "none"


def contrast(a, b):
    def lum(c):
        return sum(w * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), c))
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# ---- text layout ----------------------------------------------------------------------------------------------------
def spacing(levels, tag, default):
    """(share of the line, points): the nearest a:lnSpc, a:spcBef or a:spcAft in the chain; one of the two is set."""
    for x in levels:
        node = x.find(qn(f"a:{tag}"))
        if node is not None and len(node):
            v = int(node[0].get("val"))
            return (v / 100000, None) if node[0].tag == qn("a:spcPct") else (None, v / 100)
    return default, None


def text_facts(look, shape):
    """Height the text needs in points, its anchor, whether the box grows, and every run as (text, size, bold, font, colour)."""
    bases = look.bases(shape)
    styles = look.styles(shape)
    chain = [x for b in bases if (x := b.element.find(f"{qn('p:txBody')}/{qn('a:bodyPr')}")) is not None]

    def body(name, default):
        return next((b.get(name) for b in chain if b.get(name) is not None), default)

    fit = next((c for b in chain for c in b if c.tag in (qn("a:normAutofit"), qn("a:noAutofit"), qn("a:spAutoFit"))), None)
    scale = int(fit.get("fontScale", 100000)) / 100000 if fit is not None else 1
    tight = 1 - int(fit.get("lnSpcReduction", 0)) / 100000 if fit is not None else 1
    cols = int(body("numCol", 1))
    inner = shape.width / PT - (int(body("lIns", 91440)) + int(body("rIns", 91440))) / PT
    vertical = body("vert", "horz") != "horz"        # turned text is not measured
    font_ref = shape.element.find(f"{qn('p:style')}/{qn('a:fontRef')}")
    need, runs = (int(body("tIns", 45720)) + int(body("bIns", 45720))) / PT, []
    for n, para in enumerate(shape.text_frame.paragraphs):
        levels = look.level(styles, para)
        sizes = []
        for r in para.runs or [None]:
            rpr = r._r.rPr if r is not None else para._p.find(qn("a:endParaRPr"))
            props = look.run_props(rpr, levels)

            def first(name, default):
                return next((p.get(name) for p in props if p.get(name) is not None), default)   # noqa: B023

            face = next((f.get("typeface") for p in props if (f := p.find(qn("a:latin"))) is not None), "+mn-lt")
            size, bold = int(first("sz", 1800)) / 100 * scale, first("b", "0") in ("1", "true")
            sizes.append((size, bold, look.fonts.get(face, face), first("cap", "none") == "all"))
            if r is not None and r.text.strip():
                own = rpr.find(qn("a:solidFill")) if rpr is not None else None
                fill = own if own is not None else font_ref if font_ref is not None and len(font_ref) else \
                    next((f for p in props if (f := p.find(qn("a:solidFill"))) is not None), None)
                runs.append((r.text, size, bold, face, look.rgb(fill) if fill is not None else look.scheme("tx1")))
        size, bold, face, caps = max(sizes)
        text = para.text.upper() if caps else para.text
        pct, pts = spacing(levels, "lnSpc", 1)
        margin = next((int(x.get("marL")) for x in levels if x.get("marL") is not None), 0) / PT
        room = inner / cols - margin if body("wrap", "square") != "none" else 1e9
        need += wrap(text, face, size, bold, room) * (pts if pts is not None else size * LINE * pct * tight)
        for tag in ("spcBef", "spcAft") if n else ("spcAft",):       # PowerPoint drops the space before the first paragraph
            pct, pts = spacing(levels, tag, 0)
            need += pts if pts is not None else size * LINE * pct
    return {"need": 0 if vertical else need / cols, "vertical": vertical, "runs": runs, "grows": fit is not None and fit.tag == qn("a:spAutoFit"), "anchor": body("anchor", "t")}


# ---- the checks -----------------------------------------------------------------------------------------------------
def flat(shapes, group=0):
    """(shape, id of its group or 0): a group counts as one shape for position; its members are listed too, for their text."""
    for s in shapes:
        yield s, group
        if s.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from flat(s.shapes, s.shape_id)


def alt(shape):
    node = shape.element.xpath(".//p:cNvPr")[0]
    text = node.get("descr", "").strip()
    return (text and not re.search(r"\.(?:png|jpe?g|gif|svg|emf|wmf|bmp|tiff?)$", text, re.I)) or any("decorative" in etree.QName(e).localname and e.get("val") == "1" for e in node.iter()
                                                if isinstance(e.tag, str))


def has_outline(look, pic):
    return any(b.element.xpath("./p:spPr/a:prstGeom | ./p:spPr/a:custGeom") for b in look.bases(pic))


def kind_of(s):
    return "table" if getattr(s, "has_table", False) and s.has_table else "chart" if getattr(s, "has_chart", False) and s.has_chart else \
        "picture" if s.element.tag == qn("p:pic") else "group" if s.shape_type == MSO_SHAPE_TYPE.GROUP else "text" if s.has_text_frame and s.text_frame.text.strip() else "shape"


def table_height(look, shape):
    total = 0
    tbl = shape.table
    for row in tbl.rows:
        need = row.height / PT
        for c, cell in enumerate(row.cells):
            if cell.text.strip() and not cell.is_spanned:
                size = max((r.font.size.pt for p in cell.text_frame.paragraphs for r in p.runs if r.font.size), default=18)
                bold = any(r.font.bold for p in cell.text_frame.paragraphs for r in p.runs)
                width = sum(tbl.columns[k].width for k in range(c, c + max(cell.span_width, 1))) / PT - (cell.margin_left + cell.margin_right) / PT
                need = max(need, sum(wrap(p.text, look.fonts["+mn-lt"], size, bold, width) for p in cell.text_frame.paragraphs) * size * LINE
                           + (cell.margin_top + cell.margin_bottom) / PT)
        total += need
    return total


def package(path):
    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for rels in (n for n in names if n.endswith(".rels")):
            base = os.path.dirname(os.path.dirname(rels))
            for r in etree.fromstring(z.read(rels)):
                target = r.get("Target", "")
                if r.get("TargetMode") != "External":
                    part = target.lstrip("/") if target.startswith("/") else os.path.normpath(os.path.join(base, target)).replace("\\", "/")
                    if part.split("#")[0] not in names and part != ".":
                        out.append((0, "package", f"{rels} points at {part}, which is not in the file"))
    return out


def check(path):
    """[(slide number or 0, DEFECT|WARN, rule, message)]"""
    out = [(n, "DEFECT", rule, msg) for n, rule, msg in package(path)]
    prs = Presentation(path)
    sw, sh = prs.slide_width, prs.slide_height
    seen, tops, layouts = defaultdict(list), defaultdict(list), []
    for n, slide in enumerate(prs.slides, 1):
        d = lambda rule, msg: out.append((n, "DEFECT", rule, msg))   # noqa: B023,E731
        w = lambda rule, msg: out.append((n, "WARN", rule, msg))     # noqa: B023,E731
        look = Look(prs, slide)
        ids = Counter(e.get("id") for e in slide.element.iter(qn("p:cNvPr")))
        for i in (i for i, c in ids.items() if c > 1):
            d("package", f"{ids[i]} shapes share the id {i}")
        prompts = {ph.placeholder_format.idx: ph.text_frame.text.strip() for ph in slide.slide_layout.placeholders if ph.has_text_frame}
        boxes, kinds, hard, small, words = [], Counter(), 0, [], []
        title = next((p for p in slide.placeholders if p.placeholder_format.type in TITLES), None)
        opener = any(p.placeholder_format.type in (PH.CENTER_TITLE, PH.SUBTITLE) for p in slide.placeholders) or \
            (title is not None and title.top is not None and title.top > sh * 0.25)
        for s, group in flat(slide.shapes):
            kind = kind_of(s)
            kinds[kind] += 1
            where = f"'{s.name}'"
            ph = s.placeholder_format.type if s.is_placeholder else None
            if ph in FURNITURE:
                words.append(s.text_frame.text)
                continue
            if s.is_placeholder and kind == "shape" and s.has_text_frame:
                d("empty", f"{where} is an empty placeholder")
                continue
            if kind in ("picture", "chart", "table", "group") and not alt(s):
                d("alt_text", f"{where} ({kind}) has no alternative text")
            if kind == "picture" and not has_outline(look, s):
                d("invisible", f"{where}: neither the picture nor its layout placeholder has an outline shape (a:prstGeom); PowerPoint does not draw it")
            x, y, cx, cy = (v or 0 for v in (s.left, s.top, s.width, s.height))
            if 45 < (getattr(s, "rotation", 0) or 0) % 180 < 135:       # turned on its side: width and height change places
                x, y, cx, cy = x + (cx - cy) // 2, y + (cy - cx) // 2, cy, cx
            if kind == "table":
                need = table_height(look, s) * PT
                if y + need > sh * 1.005:
                    d("overflow", f"{where}: the table needs {need / 914400:.1f} in and runs off the slide")
                cy = max(cy, need)
                sizes = [r.font.size.pt for c in s.table.iter_cells() for p in c.text_frame.paragraphs for r in p.runs if r.font.size]
                if sizes and min(sizes) < 12:
                    (d if min(sizes) < 10 else w)("tiny" if min(sizes) < 10 else "small_text", f"{where}: table text at {min(sizes):g} pt")
                words.append(" ".join(c.text for c in s.table.iter_cells()))
            if kind == "text":
                text = s.text_frame.text.strip()
                words.append(text)
                facts = text_facts(look, s)
                need, height = facts["need"], (s.height or 0) / PT
                source = text.lower().startswith(("source", "note"))
                if need > height * SLACK + 2 and not facts["grows"]:
                    d("overflow", f"{where}: the text needs about {need:.0f} pt of height, the box has {height:.0f}: '{text[:40]}'")
                if (m := LEFTOVER.search(text)) or (s.is_placeholder and text == prompts.get(s.placeholder_format.idx)):
                    d("leftover", f"{where}: sample text '{(m.group(0) if m else text)[:40]}'")
                fill, below = look.shape_fill(s), None
                if fill == "none":
                    for b in (b for b in reversed(boxes) if b["group"] == group):       # the nearest filled shape under the text
                        mx, my = x + cx / 2, y + cy / 2
                        if b["x"] <= mx <= b["x"] + b["cx"] and b["y"] <= my <= b["y"] + b["cy"] and b["fill"] != "none":
                            below = b["fill"]
                            break
                    else:
                        art = look.drawn_under(x + cx / 2, y + cy / 2)
                        below = look.background() if art == "none" else art
                ground = below if fill == "none" else fill
                worst, set_here = None, set(s.element.xpath(".//a:rPr/a:latin/@typeface"))
                for run, size, bold, face, colour in facts["runs"]:
                    name = look.fonts.get(face, face)
                    if name not in look.fonts.values() and face in set_here:      # a font the template's layout sets is its own choice
                        d("font", f"{where}: '{run[:25]}' is in {name}; the theme has {' and '.join(sorted(set(look.fonts.values())))}")
                    if size < 10:
                        d("tiny", f"{where}: '{run[:25]}' at {size:g} pt")
                    elif size < 14 and not source:
                        small.append(size)
                    if ground and colour:
                        ratio = contrast(colour, ground)
                        if ratio < (3 if size >= 18 or (bold and size >= 14) else 4.5) and (worst is None or ratio < worst[0]):
                            worst = (ratio, run)
                if worst:
                    own = not s.is_placeholder or s.element.xpath("./p:spPr/a:solidFill | .//a:rPr/a:solidFill")
                    msg = f"{where}: '{worst[1][:25]}' has {worst[0]:.1f}:1 against its background"
                    d("contrast", msg) if own else w("template_contrast", msg + "; the colours are the template's own, tell its owner")
                if fill == "none":                      # for overlaps, a text shape is as tall as its text
                    used = min(need * PT, cy) if not facts["grows"] else need * PT
                    y, cy = {"b": (y + cy - used, used), "ctr": (y + (cy - used) / 2, used)}.get(facts["anchor"], (y, used))
            hard += len(s.element.xpath(".//a:srgbClr")) if kind != "group" else 0
            placed = not s.is_placeholder or s.element.xpath("./p:spPr/a:xfrm | ./p:xfrm")      # else the template put it there
            if not group and placed and (x < -sw * 0.005 or y < -sh * 0.005 or x + cx > sw * 1.005 or y + cy > sh * 1.005):
                if not (kind == "table" and out[-1][2] == "overflow"):
                    (w if kind == "picture" else d)("off_slide", f"{where} reaches outside the slide" + ("; fine when it bleeds off on purpose" if kind == "picture" else ""))
            boxes.append({"s": s, "group": group, "kind": kind, "x": x, "y": y, "cx": cx, "cy": cy,
                          "fill": "none" if kind == "group" else None if kind == "picture" else look.shape_fill(s) if kind in ("text", "shape") else "none"})
        solid = [b for b in boxes if b["kind"] != "shape" and not b["group"]]
        for i, a in enumerate(solid):
            for b in solid[i + 1:]:
                ox = min(a["x"] + a["cx"], b["x"] + b["cx"]) - max(a["x"], b["x"])
                oy = min(a["y"] + a["cy"], b["y"] + b["cy"]) - max(a["y"], b["y"])
                if ox < 45720 or oy < 45720 or ox * oy < 0.02 * min(a["cx"] * a["cy"], b["cx"] * b["cy"]):
                    continue
                inside = ox * oy > 0.98 * min(a["cx"] * a["cy"], b["cx"] * b["cy"])
                pair = {a["kind"], b["kind"]}
                hidden = a["kind"] == "text" and b["kind"] == "picture"      # later in the list = in front
                if inside and not pair & {"chart", "table"} and not hidden:      # a label on a card or a caption on a picture is a design choice
                    continue
                if a["kind"] == "picture" and b["kind"] in ("text", "picture"):        # may be meant; text behind a picture is hidden
                    w("over_picture", f"'{b['s'].name}' lies over '{a['s'].name}': can both be read?")
                    continue
                d("overlap", f"'{a['s'].name}' ({a['kind']}) and '{b['s'].name}' ({b['kind']}) cover each other")
        for b in solid:
            share = b["cx"] * b["cy"] / (sw * sh)
            told = str(b["s"].element.xpath(".//p:cNvPr")[0].get("descr", "")).lower()
            if b["kind"] == "picture" and not kinds["chart"] and not kinds["table"] and \
                    (re.search(r"\b(?:chart|graph|table|screenshot|slide)\b", told) or (share > 0.6 and kinds["text"] <= 1)):
                w("picture_of_text", f"'{b['s'].name}' may be a picture of a chart, table or text: build it natively")
        used = [b["y"] + b["cy"] for b in boxes if not b["group"] and b["s"].shape_id != getattr(title, "shape_id", 0)
                and not (b["kind"] == "text" and b["s"].text_frame.text.strip().lower().startswith("source"))]
        if not opener and used and max(used) < sh * 0.62:
            w("empty_half", f"the content ends at {max(used) / sh:.0%} of the slide: show the point as a chart or table, or merge two slides")
        if title is None or not title.text_frame.text.strip():
            d("no_title", "no title")
        else:
            t = " ".join(title.text_frame.text.split())
            seen[t.lower()].append(n)
            if not opener:
                tops[slide.slide_layout.name].append((title.left, title.top, n))
                if TOPIC.match(t) and len(t.split()) < 6 or not (VERB.search(t) or re.search(r"\d", t)) or len(t.split()) < 3:
                    w("topic_title", f"'{t}' names a topic; say the conclusion")
        if small:
            w("small_text", f"{len(small)} text run(s) at {min(small):.0f} pt; body text reads at 14 pt or more")
        if hard:
            w("hard_colour", f"{hard} fixed colour value(s); theme colours follow the template")
        if (kinds["chart"] or kinds["table"]) and not re.search(r"\bsources?\b", " ".join(words), re.I):
            w("no_source", "a chart or table without a source line")
        layouts.append((slide.slide_layout.name, not (kinds["chart"] or kinds["table"] or kinds["picture"] or kinds["group"])))
    for t, where in seen.items():
        if len(where) > 1:
            out.append((where[1], "WARN", "repeated_title", f"same title as slide {where[0]}: '{t[:50]}'"))
    for name, spots in tops.items():
        for left, top, n in spots[1:]:
            if abs(left - spots[0][0]) > 45720 or abs(top - spots[0][1]) > 45720:
                out.append((n, "WARN", "title_drift", f"the title sits elsewhere than on slide {spots[0][2]} (same layout)"))
    plain = Counter(name for name, text_only in layouts if text_only)
    for name, c in plain.items():
        if len(layouts) >= 6 and c > len(layouts) / 2:
            out.append((0, "WARN", "same_layout", f"{c} of {len(layouts)} slides are text on the layout '{name}'"))
    return sorted(dict.fromkeys(out), key=lambda r: (r[0], r[1])), len(layouts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        found, slides = check(a.deck)
    except Exception as e:  # noqa: BLE001 - any unreadable file is "not checked", never "clean"
        print(f"NOT CHECKED: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    bad = sum(level == "DEFECT" for _, level, _, _ in found)
    if a.json:
        print(json.dumps({"file": a.deck, "slides": slides, "ok": not bad,
                          "findings": [dict(zip(("slide", "level", "rule", "message"), f)) for f in found]}, indent=1, ensure_ascii=False))
    else:
        for n, level, rule, msg in found:
            print(f"{level} {'deck' if not n else f'slide {n}'} {rule}: {msg}")
        print(f"checked {slides} slides: {bad} defect(s), {len(found) - bad} warning(s). Now render every slide and look.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
