#!/usr/bin/env python3
"""starter_template.py: a plain, neutral 16:9 PowerPoint template, for a deck that has no company template.

  python starter_template.py <out.pptx>

It is python-pptx's built-in template with its theme colours, fonts, master and layouts rewritten: titles top left at 28 pt,
body text at 18 pt, footer and slide number on every layout, and layouts with real chart, table and picture placeholders.
build_deck.py uses it when the outline names no template. A company template always wins over it.
"""
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.oxml import parse_xml
from pptx.util import Emu, Inches

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
COLOURS = {"dk1": "1F2933", "lt1": "FFFFFF", "dk2": "123B3A", "lt2": "EEF2F1", "accent1": "1F6F6B", "accent2": "B4501E",
           "accent3": "5B6770", "accent4": "7D6218", "accent5": "4A5A9A", "accent6": "7A3E65", "hlink": "1F6F6B", "folHlink": "7A3E65"}
FONT = "Calibri"        # ships with Office, and LibreOffice has a substitute of the same width
L, W = 0.6, 12.13       # left margin and content width, inches
TOP, H = 1.75, 4.95     # content area
GUTTER = 0.45
COL = (W - GUTTER) / 2
TITLE = ("title", None, "Title", L, 0.5, W, 1.05)
# layout name -> (type attribute, dark background, placeholders: type, idx, name, x, y, w, h)
LAYOUTS = {
    "Title Slide": ("title", True, [("ctrTitle", None, "Title", L, 2.1, 11, 1.7), ("subTitle", 1, "Subtitle", L, 3.95, 11, 1.2)]),
    "Section Header": ("secHead", True, [("title", None, "Title", L, 2.6, 11, 1.4), ("body", 1, "Text", L, 4.1, 11, 1.0)]),
    "Title and Content": ("obj", False, [TITLE, (None, 1, "Content", L, TOP, W, H)]),
    "Two Content": ("twoObj", False, [TITLE, (None, 1, "Content left", L, TOP, COL, H), (None, 2, "Content right", L + COL + GUTTER, TOP, COL, H)]),
    "Chart and Text": ("chartAndTx", False, [TITLE, ("chart", 13, "Chart", L, TOP, 7.9, H), ("body", 14, "Text", L + 8.35, TOP, W - 8.35, H)]),
    "Title and Chart": ("chart", False, [TITLE, ("chart", 13, "Chart", L, TOP, W, H)]),
    "Title and Table": ("tbl", False, [TITLE, ("tbl", 13, "Table", L, TOP, W, H)]),
    "Picture and Text": ("clipArtAndTx", False, [TITLE, ("pic", 13, "Picture", L, TOP, 7.2, H), ("body", 14, "Text", L + 7.65, TOP, W - 7.65, H)]),
    "Title Only": ("titleOnly", False, [TITLE]),
    "Blank": ("blank", False, []),
}
FOOT = [("dt", 10, "Date", 9.1, 1.9), ("ftr", 11, "Footer", L, 8.0), ("sldNum", 12, "Slide Number", 11.73, 1.0)]


def _sp(n, kind, idx, name, x, y, w, h, ink=None, prompt="", small=False, right=False):
    """One placeholder as XML. `ink`: the text colour on a dark layout; `small`: footer, date and slide number."""
    ph = (f' type="{kind}"' if kind else "") + (f' idx="{idx}"' if idx is not None else "")
    ox, oy, cx, cy = (int(Inches(v)) for v in (x, y, w, h))
    title = kind in ("title", "ctrTitle")
    anchor, style, text = "", "", f'<a:r><a:rPr lang="en-GB"/><a:t>{prompt}</a:t></a:r>' if prompt else ""
    if small:
        anchor, style = ' anchor="ctr"', f'<a:lvl1pPr algn="{"r" if right else "l"}"><a:buNone/><a:defRPr sz="1100"/></a:lvl1pPr>'
    elif ink:
        anchor = ' anchor="b"' if title else ""
        size = 'sz="3600" b="1"' if kind == "ctrTitle" else 'sz="3200" b="1"' if title else 'sz="2000"'
        style = (f'<a:lvl1pPr marL="0" indent="0"><a:buNone/><a:defRPr {size}><a:solidFill><a:schemeClr val="{ink}"/></a:solidFill></a:defRPr></a:lvl1pPr>')
    if kind == "sldNum":
        text = '<a:fld id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}" type="slidenum"><a:rPr lang="en-GB"/><a:t>&#8249;#&#8250;</a:t></a:fld>'
    return (f'<p:sp {NS}><p:nvSpPr><p:cNvPr id="{n}" name="{name} {n}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            f'<p:nvPr><p:ph{ph}/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="{ox}" y="{oy}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            f'<p:txBody><a:bodyPr{anchor}/><a:lstStyle>{style}</a:lstStyle><a:p>{text}</a:p></p:txBody></p:sp>')


def _fill_tree(part, shapes, dark=False):
    tree = part.element.find("{*}cSld/{*}spTree")
    for child in list(tree)[2:]:
        tree.remove(child)
    for xml in shapes:
        tree.append(parse_xml(xml))
    csld = tree.getparent()
    for bg in csld.findall("{*}bg"):
        csld.remove(bg)
    if dark:
        csld.insert(0, parse_xml(f'<p:bg {NS}><p:bgPr><a:solidFill><a:schemeClr val="tx2"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'))


def _theme(prs):
    part = next(r.target_part for r in prs.slide_master.part.rels.values() if r.reltype.endswith("/theme"))
    xml = part.blob.decode("utf-8")
    for tag, rgb in COLOURS.items():
        xml = re.sub(rf"<a:{tag}>.*?</a:{tag}>", f'<a:{tag}><a:srgbClr val="{rgb}"/></a:{tag}>', xml, count=1, flags=re.S)
    xml = re.sub(r'(<a:(?:major|minor)Font><a:latin typeface=")[^"]*', rf"\g<1>{FONT}", xml).replace('name="Office Theme"', 'name="Neutral starter"')
    part._blob = xml.encode("utf-8")


def starter():
    """A Presentation with no slides: the neutral template."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    _theme(prs)
    master = prs.slide_master
    foot = [_sp(20 + i, k, idx, name, x, 6.95, w, 0.35, small=True, right=k != "ftr") for i, (k, idx, name, x, w) in enumerate(FOOT)]
    _fill_tree(master, [_sp(2, "title", None, "Title", *TITLE[3:], prompt="Title: state the conclusion"),
                        _sp(3, "body", 1, "Text", L, TOP, W, H, prompt="Text")] + foot)
    st = master.element.find("{*}txStyles")
    t = st.find("{*}titleStyle/{*}lvl1pPr")
    t.set("algn", "l")
    t.find("{*}defRPr").set("sz", "2800")
    t.find("{*}defRPr").set("b", "1")
    for lvl, size in ((1, 1800), (2, 1600), (3, 1400), (4, 1400), (5, 1400)):
        ppr = st.find(f"{{*}}bodyStyle/{{*}}lvl{lvl}pPr")
        ppr.set("marL", str(228600 * lvl))
        ppr.set("indent", "-228600")
        pct = ppr.find("{*}spcBef/{*}spcPct")
        pct.set("val", "50000" if lvl == 1 else "25000")
        ppr.find("{*}defRPr").set("sz", str(size))
    layouts = list(prs.slide_layouts)
    for lo, (name, (kind, dark, phs)) in zip(layouts, LAYOUTS.items()):
        ink = "bg1" if dark else None
        shapes = [_sp(2 + i, k, idx, nm, *box, ink=ink, prompt="Title: state the conclusion" if k and "itle" in k.lower() and k != "subTitle" else "Text")
                  for i, (k, idx, nm, *box) in enumerate(phs)]
        _fill_tree(lo, shapes + ([] if dark else foot), dark)
        lo.element.set("type", kind)
        lo.element.find("{*}cSld").set("name", name)
    for lo in layouts[len(LAYOUTS):]:
        prs.slide_layouts.remove(lo)
    etree.cleanup_namespaces(master.element)
    return prs


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2 or not sys.argv[1].lower().endswith(".pptx"):
        sys.exit(__doc__)
    starter().save(sys.argv[1])
    print(f"wrote {sys.argv[1]}")
