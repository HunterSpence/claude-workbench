"""check_deck.py: one deliberately broken deck per rule, and a clean deck that must stay silent."""
import contextlib
import importlib.util
import io
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@unittest.skipUnless(importlib.util.find_spec("pptx"), "needs python-pptx")
class CheckDeckTest(unittest.TestCase):
    def setUp(self):
        import build_deck
        import check_deck
        from PIL import Image
        self.bd, self.cd = build_deck, check_deck
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.pic = os.path.join(self.d, "pic.png")
        Image.new("RGB", (400, 200), (30, 90, 160)).save(self.pic)

    def rules(self, change=None, spec=None, level="DEFECT"):
        """The rules that fire on a clean one-slide deck after `change(slide, prs)` broke it."""
        prs, _ = self.bd.build({"slides": [spec or {"title": "Wait fell to 4 hours", "bullets": ["One queue feeds both teams"]}]}, self.d)
        if change:
            change(prs.slides[0], prs)
        path = os.path.join(self.d, "x.pptx")
        prs.save(path)
        return {rule for _, lvl, rule, _ in self.cd.check(path)[0] if lvl == level}

    def box(self, slide, text, x=1, y=5, w=3, h=1, **font):
        from pptx.util import Inches, Pt
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tb.text_frame.word_wrap = True
        tb.text_frame.text = text
        run = tb.text_frame.paragraphs[0].runs[0]
        run.font.size = Pt(font.get("size", 16))
        run.font.name = font.get("name")
        return tb, run

    def test_a_clean_deck_is_silent(self):
        full = {"title": "Wait fell to 4 hours", "bullets": ["One queue"], "source": "tickets",
                "chart": {"categories": ["a", "b"], "series": {"h": [9, 4]}}}
        for spec in (None, full):
            self.assertEqual(self.rules(spec=spec), set())
        self.assertEqual(self.rules(spec=full, level="WARN"), set())
        self.assertEqual(self.rules(level="WARN"), {"empty_half"}, "one bullet on an otherwise bare slide")

    def test_every_defect_rule_fires(self):
        from pptx.dml.color import RGBColor
        from pptx.enum.text import MSO_AUTO_SIZE
        from pptx.util import Inches

        def pale(slide, _):
            _, run = self.box(slide, "hard to read")
            run.font.color.rgb = RGBColor(0xC8, 0xC8, 0xC8)

        def same_id(slide, _):
            tb, _ = self.box(slide, "twin")
            tb._element.xpath(".//p:cNvPr")[0].set("id", str(slide.shapes[0].shape_id))

        def unseen(slide, _):
            pic = slide.shapes.add_picture(self.pic, Inches(5), Inches(4), Inches(2))
            pic._element.xpath(".//p:cNvPr")[0].set("descr", "Blue box")
            pic._element.spPr.remove(pic._element.xpath(".//a:prstGeom")[0])

        def fixed(slide, _):
            tb, _ = self.box(slide, "far too many words for this small box " * 6, h=0.5)
            tb.text_frame.auto_size = MSO_AUTO_SIZE.NONE

        cases = {
            "overflow": fixed,
            "off_slide": lambda s, _: self.box(s, "a box that grows with its text runs off the foot of the slide " * 6, y=6.5),
            "overlap": lambda s, _: (self.box(s, "first text here"), self.box(s, "second text here", x=1.3, y=5.1)),
            "leftover": lambda s, _: self.box(s, "Lorem ipsum dolor"),
            "empty": lambda s, _: s.placeholders[1].text_frame.clear(),
            "contrast": pale,
            "font": lambda s, _: self.box(s, "other face", name="Comic Sans MS"),
            "tiny": lambda s, _: self.box(s, "small print", size=8),
            "overlap ": lambda s, _: self.box(s, "words behind the picture", x=5, y=4) and s.shapes.add_picture(self.pic, Inches(5), Inches(3.9), Inches(3)),
            "alt_text": lambda s, _: s.shapes.add_picture(self.pic, Inches(5), Inches(4), Inches(2)),
            "invisible": unseen,
            "no_title": lambda s, _: s.shapes.title.text_frame.clear(),
            "package": same_id,
        }
        for rule, change in cases.items():
            self.assertIn(rule.strip(), self.rules(change), rule)

    def test_text_over_a_chart_is_an_overlap(self):
        spec = {"title": "Wait fell to 4 hours", "chart": {"categories": ["a", "b"], "series": {"h": [9, 4]}}, "source": "tickets"}
        self.assertIn("overlap", self.rules(lambda s, _: self.box(s, "note over the bars", x=4, y=3), spec))

    def test_text_on_a_card_and_dark_background_are_fine(self):
        from pptx.enum.dml import MSO_THEME_COLOR
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches

        def card(slide, _):
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(4.8), Inches(4), Inches(1.5))
            shape.fill.solid()
            shape.fill.fore_color.theme_color = MSO_THEME_COLOR.TEXT_2
            _, run = self.box(slide, "white on dark", x=1.2, y=5)
            run.font.color.theme_color = MSO_THEME_COLOR.BACKGROUND_1
        self.assertEqual(self.rules(card), set())
        self.assertEqual(self.rules(spec={"title": "Approve option C", "subtitle": "For the board"}), set())

    def test_warnings(self):
        chart = {"categories": ["a"], "series": {"h": [9]}}
        self.assertTrue({"topic_title", "no_source"} <= self.rules(spec={"title": "Costs", "chart": chart}, level="WARN"))
        self.assertIn("small_text", self.rules(lambda s, _: self.box(s, "a bit small", size=12), level="WARN"))
        self.assertIn("over_picture", self.rules(lambda s, _: (s.shapes.add_picture(self.pic, 4600000, 3600000, 2700000), self.box(s, "a longer label in front", x=4.5, y=4.2)), level="WARN"))
        self.assertIn("picture_of_text", self.rules(spec={"title": "Users grew 40%", "image": "pic.png", "alt": "Screenshot of a table"}, level="WARN"))

    def test_estimate_matches_what_powerpoint_measured(self):
        """Text height in points that PowerPoint reported (BoundHeight plus 7.2 pt of insets) for the same box."""
        if os.name != "nt" or not self.cd._font("Arial", False):
            self.skipTest("needs the Windows fonts")
        prs = self.bd.build({"slides": [{"title": "T"}]}, self.d)[0]
        tb, _ = self.box(prs.slides[0], "the pilot kept three branches open until nine and most visitors came to study or work", w=3, size=18, name="Arial")
        self.assertAlmostEqual(self.cd.text_facts(self.cd.Look(prs, prs.slides[0]), tb)["need"], self.MEASURED, places=1)
    MEASURED = 93.6

    def test_capitals_need_more_room_and_a_template_colour_is_only_a_warning(self):
        prs = self.bd.build({"slides": [{"title": "Wait fell to 4 hours a week", "bullets": ["x"]}]}, self.d)[0]
        slide = prs.slides[0]
        tb, run = self.box(slide, "the pilot kept three branches open until nine and most visitors came", w=3, size=18)
        plain = self.cd.text_facts(self.cd.Look(prs, slide), tb)["need"]
        run._r.get_or_add_rPr().set("cap", "all")
        self.assertGreater(self.cd.text_facts(self.cd.Look(prs, slide), tb)["need"], plain)

        def pale_theme(slide, prs):
            style = prs.slide_master.element.xpath("./p:txStyles/p:titleStyle/a:lvl1pPr/a:defRPr/a:solidFill/a:schemeClr")[0]
            style.set("val", "bg2")
        self.assertEqual(self.rules(pale_theme), set())
        self.assertIn("template_contrast", self.rules(pale_theme, level="WARN"))

    def test_exit_codes(self):
        path = os.path.join(self.d, "notes.pptx")
        with open(path, "w") as f:
            f.write("not a deck")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.cd.main([path]), 2)
        self.assertIn("NOT CHECKED", err.getvalue())


if __name__ == "__main__":
    unittest.main()
