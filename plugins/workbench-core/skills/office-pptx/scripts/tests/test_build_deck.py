import importlib.util, json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@unittest.skipUnless(importlib.util.find_spec("pptx"), "needs python-pptx")
class BuildDeckTest(unittest.TestCase):
    def setUp(self):
        import build_deck
        from PIL import Image
        self.bd = build_deck
        self.d = tempfile.mkdtemp()
        Image.new("RGB", (400, 200), (30, 90, 160)).save(os.path.join(self.d, "pic.png"))
        self.outline = {"slides": [
            {"title": "Quarterly review", "subtitle": "Platform team", "notes": "Open with the headline."},
            {"title": "What changed", "bullets": ["Faster builds", ["cache hits up", "fewer retries"], "New owner"]},
            {"title": "Costs", "table": {"columns": ["Item", "Q2", "Q3"], "rows": [["Compute", 12, 9], ["Storage", 3, None]]}},
            {"title": "Trend", "chart": {"type": "line", "categories": ["Jan", "Feb", "Mar"], "series": {"Users": [10, 14, 19]},
                                         "data_labels": True, "number_format": "0"}},
            {"title": "Diagram", "image": "pic.png"},
            {"title": "x" * 91, "bullets": [str(i) for i in range(9)]},
        ]}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def build(self, outline):
        p = os.path.join(self.d, "outline.json")
        with open(p, "w") as f:
            json.dump(outline, f)
        out = os.path.join(self.d, "deck.pptx")
        self.assertIn(self.bd.main(["build", p, out]), (0, 1))      # 1: built, and the check found something
        from pptx import Presentation
        return Presentation(out)

    def test_every_slide_kind(self):
        from pptx.enum.chart import XL_CHART_TYPE
        is_pic = lambda sh: sh._element.tag.endswith("}pic")   # noqa: E731 - in a placeholder or free
        prs = self.build(self.outline)
        s = list(prs.slides)
        self.assertEqual(len(s), 6)
        self.assertEqual(s[0].shapes.title.text, "Quarterly review")
        self.assertEqual(s[0].notes_slide.notes_text_frame.text, "Open with the headline.")
        body = [sh for sh in s[1].placeholders if sh.placeholder_format.idx == 1][0]
        self.assertEqual([(p.text, p.level) for p in body.text_frame.paragraphs],
                         [("Faster builds", 0), ("cache hits up", 1), ("fewer retries", 1), ("New owner", 0)])
        tbl = next(sh for sh in s[2].shapes if sh.has_table).table
        self.assertEqual((tbl.cell(0, 2).text, tbl.cell(1, 1).text, tbl.cell(2, 2).text), ("Q3", "12", ""))
        chart = next(sh for sh in s[3].shapes if sh.has_chart).chart
        self.assertEqual(chart.chart_type, XL_CHART_TYPE.LINE_MARKERS)
        self.assertEqual(list(chart.plots[0].categories), ["Jan", "Feb", "Mar"])
        self.assertFalse(chart.has_legend)
        self.assertTrue(any(is_pic(sh) for sh in s[4].shapes))
        for i in (2, 3, 4):   # table, chart, image: content sits wholly below a top title
            title = s[i].shapes.title
            content = next(sh for sh in s[i].shapes if sh.has_table or sh.has_chart or is_pic(sh))
            self.assertNotIn("title slide", s[i].slide_layout.name.lower())
            self.assertLessEqual(title.top + title.height, content.top, f"slide {i + 1}: title overlaps content")
            self.assertLessEqual(content.top + content.height, prs.slide_height, f"slide {i + 1}: content runs off the slide")
        for slide in s:   # no leftover "Click to add text" boxes
            self.assertFalse([ph for ph in slide.placeholders if ph.has_text_frame and not ph.text_frame.text.strip()])

    def test_default_deck_is_16_9_and_layouts_fill_it(self):
        prs = self.build({"slides": [{"title": "Short", "bullets": ["a"]}]})
        self.assertEqual((prs.slide_width, prs.slide_height), (12192000, 6858000))     # 13.333 x 7.5 in
        self.assertAlmostEqual(prs.slide_width / prs.slide_height, 16 / 9, places=2)
        title = list(prs.slides)[0].shapes.title
        self.assertGreater(title.width, prs.slide_width * 0.8, "layouts were stretched to the new width")
        self.assertLessEqual(title.left + title.width, prs.slide_width)

    def test_long_title_never_overlaps_body(self):
        long = "Build time fell forty percent after we moved the dependency cache next to the runners " * 2
        prs = self.build({"slides": [{"title": long.strip(), "bullets": ["one", "two"]},
                                     {"title": long.strip(), "table": {"columns": ["A"], "rows": [ ["1"] ]}},
                                     {"title": "Short title", "bullets": ["x"]}]})
        s = list(prs.slides)
        body = next(ph for ph in s[0].placeholders if ph.placeholder_format.idx == 1)
        title = s[0].shapes.title
        self.assertLessEqual(title.top + title.height, body.top, "title bottom stays above the body top")
        self.assertLessEqual(body.top + body.height, prs.slide_height)
        sizes = {r.font.size.pt for p in title.text_frame.paragraphs for r in p.runs if r.font.size}
        self.assertTrue(sizes and max(sizes) < 28, "the long title was shrunk")
        tbl = next(sh for sh in s[1].shapes if sh.has_table)
        self.assertLessEqual(s[1].shapes.title.top + s[1].shapes.title.height, tbl.top)
        self.assertFalse([r for p in s[2].shapes.title.text_frame.paragraphs for r in p.runs if r.font.size],
                         "a short title keeps the template size")

    def test_bar_chart_lists_first_category_on_top(self):
        prs = self.build({"slides": [{"title": "Top three", "chart": {"type": "bar", "categories": ["A", "B", "C"],
                                                                     "series": {"n": [3, 2, 1]}}}]})
        chart = next(sh for sh in list(prs.slides)[0].shapes if sh.has_chart).chart
        self.assertTrue(chart.category_axis.reverse_order)
        xml = chart._chartSpace.xml
        self.assertIn('<c:orientation val="maxMin"/>', xml)
        self.assertIn('<c:crosses val="max"/>', xml.split("<c:valAx>")[1], "the value axis crosses at the max category")

    def test_paths_stay_inside_the_outline_folder(self):
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, True)
        shutil.copy(os.path.join(self.d, "pic.png"), os.path.join(outside, "x.png"))
        for bad in (os.path.join(outside, "x.png"), "../x.png", "\\\\server\\share\\x.png", "//server/share/x.png",
                    "http://example.com/x.png"):
            with self.assertRaises(SystemExit, msg=bad):
                self.bd.build({"slides": [{"title": "t", "image": bad}]}, self.d)
        with self.assertRaises(SystemExit):
            self.bd.build({"template": os.path.join(outside, "t.pptx"), "slides": []}, self.d)
        prs, _ = self.bd.build({"slides": [{"title": "t", "image": os.path.join(outside, "x.png")}]}, self.d, True)
        self.assertEqual(len(prs.slides), 1)

    def test_text_and_visual_never_share_an_area(self):
        """Bullets with a chart used to be drawn on top of each other, on the first layout that had a text placeholder."""
        spec = {"title": "Wait fell to 4 hours", "bullets": ["One queue"], "source": "ticket system"}
        for kind, value in (("chart", {"categories": ["a", "b"], "series": {"h": [9, 4]}, "highlight": "b"}),
                            ("table", {"columns": ["Team", "Hours"], "rows": [ ["A", "9"] ]}), ("image", "pic.png")):
            prs = self.build({"footer": "Review", "slides": [{**spec, kind: value}]})
            slide = prs.slides[0]
            text = next(ph for ph in slide.placeholders if ph.has_text_frame and ph.text_frame.text == "One queue")
            visual = next(sh for sh in slide.shapes if getattr(sh, "has_chart", False) or getattr(sh, "has_table", False) or sh._element.tag.endswith("}pic"))
            self.assertTrue(text.left + text.width <= visual.left or visual.left + visual.width <= text.left, kind)
            self.assertTrue(visual.is_placeholder, f"{kind}: sits in the layout's placeholder")
            names = " ".join(sh.name for sh in slide.shapes)
            self.assertIn("Footer", names)
            self.assertIn("Slide Number", names)
            self.assertIn("Source: ticket system", [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame])

    def test_a_picture_or_vertical_layout_is_never_taken_for_a_chart(self):
        """On Office's own designs the first version picked 'Vertical Title and Text' for tables and left a picture area empty beside a chart."""
        from pptx import Presentation
        tpl = Presentation()                            # python-pptx's own: it has vertical, caption and picture layouts
        tpl.save(os.path.join(self.d, "p.pptx"))
        chart = {"categories": ["a"], "series": {"h": [9]}}
        prs = self.build({"template": "p.pptx", "slides": [{"title": "T is 4", "chart": chart}, {"title": "T is 5", "bullets": ["x"], "chart": chart},
                                                           {"title": "T is 6", "bullets": ["x"]}, {"title": "T is 7"}]})
        self.assertEqual([s.slide_layout.name for s in prs.slides], ["Title and Content", "Two Content", "Title and Content", "Title Only"])

    def test_a_layout_with_one_text_area_is_split(self):
        from pptx import Presentation
        tpl = Presentation()
        for lo in list(tpl.slide_layouts):
            if lo.name not in ("Title Slide", "Title and Content"):
                tpl.slide_layouts.remove(lo)
        tpl.save(os.path.join(self.d, "small.pptx"))
        prs = self.build({"template": "small.pptx", "slides": [{"title": "T is 4", "bullets": ["x"], "chart": {"categories": ["a"], "series": {"h": [9]}}}]})
        body, chart = prs.slides[0].placeholders[1], next(sh for sh in prs.slides[0].shapes if sh.has_chart)
        self.assertLessEqual(body.left + body.width, chart.left)

    def test_a_note_sits_between_the_table_and_the_source(self):
        prs = self.build({"slides": [{"title": "Compute fell most", "note": "Prices held.", "source": "ledger",
                                      "table": {"columns": ["Item", "Q2"], "rows": [ ["Compute", "12"], ["Storage", "3"] ]}}]})
        at = {sh.name: sh for sh in prs.slides[0].shapes}
        table = next(sh for sh in prs.slides[0].shapes if sh.has_table)
        self.assertLessEqual(table.top + table.height, at["Note"].top)
        self.assertLessEqual(at["Note"].top + at["Note"].height, at["Source"].top)
        self.assertEqual(table.left, at["Note"].left)

    def test_a_target_is_a_dashed_line_in_the_same_native_chart(self):
        chart = {"categories": ["a", "b"], "series": {"h": [9, 4]}, "target": 5, "highlight": "b"}
        for kind, plots in (("column", 2), ("line", 1)):
            prs = self.build({"slides": [{"title": "Under 5 now", "chart": {**chart, "type": kind}}]})
            c = next(sh for sh in prs.slides[0].shapes if sh.has_chart).chart
            self.assertEqual(len(list(c.plots)), plots)
            self.assertEqual([s.name for p in c.plots for s in p.series], ["h", "Target: 5"])
            self.assertIn('<a:prstDash val="dash"/>', c._chartSpace.xml)
        with self.assertRaises(SystemExit):
            self.bd.build({"slides": [{"title": "t", "chart": {**chart, "type": "pie"}}]}, self.d)

    def test_highlight_must_name_something_in_the_chart(self):
        with self.assertRaises(SystemExit):
            self.bd.build({"slides": [{"title": "t", "chart": {"categories": ["a"], "series": {"h": [9]}, "highlight": "b"}}]}, self.d)

    def test_lint_and_template(self):
        _, warnings = self.bd.build(self.outline, self.d)
        self.assertTrue(any("slide 6: title longer" in w for w in warnings))
        self.assertTrue(any("slide 6: 9 bullets" in w for w in warnings))
        self.assertFalse(any(w.startswith("slide 2") for w in warnings))
        from pptx import Presentation
        tpl = Presentation()
        tpl.slides.add_slide(tpl.slide_layouts[0]).shapes.title.text = "SAMPLE SLIDE"
        tpl.save(os.path.join(self.d, "brand.pptx"))
        prs = self.build({"template": "brand.pptx", "slides": [{"layout": "title only", "title": "Only me"}]})
        self.assertEqual([sl.shapes.title.text for sl in prs.slides], ["Only me"])
        with self.assertRaises(SystemExit):
            self.bd.build({"slides": [{"layout": "No Such Layout", "title": "x"}]})
        with self.assertRaises(SystemExit):
            self.bd.build({"template": "brand.pptm", "slides": []}, self.d)


if __name__ == "__main__":
    unittest.main()
