"""The consulting format: its template, parts, chrome and defaults
(references/consulting-format.md)."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_deck as bd  # noqa: E402
import visual_density  # noqa: E402
from colors import Palette  # noqa: E402
from diagrams import Canvas  # noqa: E402

TEMPLATE = bd.load_template(str(ROOT / "templates" / "consulting-16x9.json"))
BLANK = bd.load_template(str(ROOT / "templates" / "blank-16x9.json"))


def canvas(template=None, lang=None) -> Canvas:
    deck = bd._StubDeck()
    if lang:
        deck.lang = lang
    return Canvas(deck, "slide", template if template is not None else TEMPLATE)


def fills(c: Canvas) -> list[str]:
    out = []
    for r in c.deck.requests:
        props = r.get("updateShapeProperties", {}).get("shapeProperties", {})
        rgb = props.get("shapeBackgroundFill", {}).get("solidFill", {}) \
            .get("color", {}).get("rgbColor")
        if rgb:
            out.append("#%02X%02X%02X" % tuple(
                round(rgb.get(k, 0) * 255) for k in ("red", "green", "blue")))
    return out


def texts(c: Canvas) -> list[str]:
    return [r["insertText"]["text"] for r in c.deck.requests if "insertText" in r]


class PaletteTest(unittest.TestCase):
    def test_sequential_runs_dark_to_pale_on_the_template_scale(self):
        p = Palette(TEMPLATE["colors"], TEMPLATE["style"])
        four = p.sequential(4)
        self.assertEqual(four, TEMPLATE["style"]["scale"])
        # Two series stay in the dark half, so neither line is near-white
        self.assertNotEqual(p.sequential(2)[1], TEMPLATE["style"]["scale"][-1])

    def test_a_template_without_a_style_keeps_the_categorical_order(self):
        p = Palette(BLANK["colors"])
        self.assertEqual(p.series(3)[0], p.primary)
        self.assertNotEqual(p.series(3), p.sequential(3))

    def test_the_consulting_template_paints_series_sequentially(self):
        p = Palette(TEMPLATE["colors"], TEMPLATE["style"])
        self.assertEqual(p.series(3), p.sequential(3))
        self.assertEqual(p.highlight, TEMPLATE["style"]["highlight"])


class WaterfallTest(unittest.TestCase):
    ITEMS = [["Start", 100, "total"], ["Up", 20], ["Down", -30], ["End", 90, "total"]]

    def test_mono_under_the_consulting_template(self):
        c = canvas()
        c.waterfall(0.5, 1.5, 5, 3, self.ITEMS)
        used = set(fills(c))
        self.assertNotIn(c.P.success.upper(), used)
        self.assertNotIn(c.P.danger.upper(), used)
        self.assertIn("−30", texts(c))   # a true minus sign

    def test_an_explicit_good_keeps_the_signed_colours(self):
        c = canvas()
        c.waterfall(0.5, 1.5, 5, 3, self.ITEMS, good="up")
        self.assertIn(c.P.danger.upper(), set(fills(c)))

    def test_other_templates_keep_their_look(self):
        c = canvas(BLANK)
        c.waterfall(0.5, 1.5, 5, 3, self.ITEMS)
        self.assertIn(c.P.success.upper(), set(fills(c)))

    def test_highlight_and_a_reference_outside_the_sum(self):
        c = canvas()
        items = self.ITEMS + [["Reference", 120, "reference"]]
        c.waterfall(0.5, 1.5, 6, 3, items, highlight="End")
        self.assertIn(c.P.highlight.upper(), set(fills(c)))


    def test_category_labels_break_between_words_not_inside_them(self):
        import pages
        from _text import FIT_WIDTH, em
        labels = ["2035 policy-off", "Residential", "Commercial", "Industry",
                  "Public sector", "Full potential", "Policy-on case"]
        width = 0.62                              # the slot on the demo's half-page chart
        size, text = pages._fit_category_labels(labels, width, 9)
        self.assertLess(size, 9)                  # it had to shrink
        per = width * FIT_WIDTH * 72.0 / size
        for tx in text:
            self.assertLessEqual(tx.count("\n") + 1, 2)
            for line in tx.split("\n"):
                self.assertLessEqual(em(line), per + 1e-9, line)
        # one size for every label, and the words themselves are kept
        self.assertEqual([tx.replace("\n", " ") for tx in text], labels)

    def test_a_slot_too_narrow_even_at_the_floor_leaves_the_label_whole(self):
        import pages
        size, text = pages._fit_category_labels(["Interconnection"], 0.2, 9)
        self.assertEqual((size, text), (7.0, ["Interconnection"]))

    def test_a_wide_slot_keeps_the_size_and_adds_no_breaks(self):
        import pages
        size, text = pages._fit_category_labels(["Start", "End"], 1.5, 9)
        self.assertEqual((size, text), (9, ["Start", "End"]))


class PartsTest(unittest.TestCase):
    def test_heatmap_checks_its_shape(self):
        c = canvas()
        with self.assertRaises(ValueError):
            c.heatmap(0.5, 1.4, 9, ["A", "B"], [["r", ["M"]]])
        with self.assertRaises(ValueError):
            c.heatmap(0.5, 1.4, 9, ["A"], [["r", ["X"]]])
        with self.assertRaises(ValueError):
            c.heatmap(0.5, 1.4, 9, ["A", "B"], [["r", ["M", "S"]]],
                      column_groups=[["G", 3]])
        bottom = c.heatmap(0.5, 1.4, 9, ["A", "B"], [["r", ["M", "-"]]],
                           legend=["M"], levels=[
                               {"key": "M", "shade": 0, "label": "Major"},
                               {"key": "-", "shade": None}])
        self.assertGreater(bottom, 1.4)
        self.assertEqual(c.audit_all(), [])

    def test_table_bars_draws_dense_rows_with_totals(self):
        c = canvas()
        rows = [["G", f"Row {i}", [3, 2, 1]] for i in range(14)]
        bottom = c.table_bars(0.5, 1.3, 9, rows, series=["a", "b", "c"],
                              row_h=0.2)
        self.assertLess(bottom, 5.0)
        self.assertIn("6", texts(c))
        with self.assertRaises(ValueError):
            c.table_bars(0.5, 1.3, 9, [["G", "r", [1, 2]]], series=["a"])

    def test_table_bars_refuses_rows_past_the_page(self):
        c = canvas()
        rows = [["", f"Row {i}", [1]] for i in range(30)]
        with self.assertRaises(ValueError):
            c.table_bars(0.5, 1.3, 9, rows, row_h=0.2)

    def test_bubble_area_follows_the_value(self):
        c = canvas()
        c.bubble_matrix(0.5, 1.5, 6, 3, ["A", "B"], [["r", [1, 4]]])
        sizes = [r["createShape"]["elementProperties"]["size"]["width"]["magnitude"]
                 for r in c.deck.requests
                 if r.get("createShape", {}).get("shapeType") == "ELLIPSE"]
        self.assertEqual(len(sizes), 2)
        # Area x4 -> diameter x2
        self.assertAlmostEqual(max(sizes) / min(sizes), 2.0, places=1)

    def test_chart_header_and_furniture(self):
        c = canvas()
        c.chart_header(0.5, 1.4, 5, "Demand", "TWh")
        c.tracker(0.5, 0.12, 7, "Demand baseline")
        c.sticker(9.5, 0.12, "Illustrative")
        self.assertIn("DEMAND BASELINE", texts(c))
        self.assertIn("ILLUSTRATIVE", texts(c))
        self.assertEqual(c.audit_all(), [])


class LineChartTest(unittest.TestCase):
    def test_none_breaks_the_line(self):
        c = canvas()
        c.linechart(0.5, 1.5, 6, 3, ["a", "b", "c", "d"],
                    [["s", [1, None, 3, 4]]], markers=False)
        lines = [r for r in c.deck.requests if "createLine" in r]
        # 4 grid lines + baseline = 5, then segments c-d only
        self.assertEqual(len(lines), 5 + 1)

    def test_year_labels_are_thinned_not_wrapped(self):
        c = canvas()
        years = [str(y) for y in range(2010, 2031)]
        c.linechart(0.5, 1.5, 4, 3, years, [["s", list(range(21))]],
                    markers=False)
        shown = [s for s in texts(c) if s in years]
        self.assertLess(len(shown), len(years))
        self.assertIn("2030", shown)
        self.assertEqual([m for m in c.audit_text_fit() if "2010" in m], [])

    def test_forecast_divider_and_reference_line(self):
        c = canvas(lang="en")
        c.linechart(0.5, 1.5, 6, 3, ["a", "b", "c", "d"],
                    [["s", [1, 2, 3, 4]]], forecast_from=2,
                    ref_lines=[{"value": 2.5, "label": "Target"}],
                    end_values="name")
        got = texts(c)
        for word in ("Actual", "Forecast", "Target", "s"):
            self.assertIn(word, got)
        self.assertEqual(c.audit_all(), [])


class HbarsTest(unittest.TestCase):
    def test_values_shrink_together_instead_of_wrapping(self):
        c = canvas()
        rows = [["A", 10, "1,234,567"], ["B", 5, "12"]]
        c.hbars(0.5, 1.5, 6, rows, value_w=0.9)
        sizes = {r["updateTextStyle"]["style"]["fontSize"]["magnitude"]
                 for r in c.deck.requests
                 if "updateTextStyle" in r
                 and r["updateTextStyle"]["style"].get("bold")}
        self.assertEqual(len(sizes), 1)
        self.assertLess(sizes.pop(), 12)
        self.assertEqual([m for m in c.audit_text_fit() if "wider" in m], [])

    def test_the_audit_catches_a_word_wider_than_its_box(self):
        c = canvas()
        c.label(0.5, 1.0, 0.6, 1.0, "1,234,567", size=12, text_fit="none")
        self.assertTrue(any("wider than its box" in m for m in c.audit_text_fit()))


class SpecDefaultsTest(unittest.TestCase):
    def spec(self, title):
        return {"slides": [{"layout": "TITLE_ONLY", "title": title,
                            "tracker": "Section", "figures": []}]}

    def test_language_is_detected_from_the_words(self):
        s = self.spec("Demand reaches three hundred terawatt hours by 2035 before policy")
        bd.apply_spec_defaults(s, BLANK)
        self.assertEqual(s["lang"], "en")
        s = self.spec("政策前の電力需要は2035年に約302TWhに達し、現在より26%多い見込みです")
        bd.apply_spec_defaults(s, BLANK)
        self.assertEqual(s["lang"], "ja")
        s = {"slides": [{"layout": "TITLE_ONLY", "title": "Short"}]}
        bd.apply_spec_defaults(s, BLANK)
        self.assertNotIn("lang", s)

    def test_a_stated_language_wins(self):
        s = self.spec("Demand reaches three hundred terawatt hours by 2035 before policy")
        s["lang"] = "ja"
        bd.apply_spec_defaults(s, BLANK)
        self.assertEqual(s["lang"], "ja")

    def test_chrome_is_added_once_and_marked(self):
        s = self.spec("Demand reaches three hundred terawatt hours by 2035 before policy")
        bd.apply_spec_defaults(s, TEMPLATE)
        bd.apply_spec_defaults(s, TEMPLATE)
        kinds = [f["type"] for f in s["slides"][0]["figures"]]
        self.assertEqual(kinds, ["tracker", "rule"])
        self.assertTrue(all(f["$chrome"] for f in s["slides"][0]["figures"]))
        self.assertEqual(s["density"], "print")

    def test_a_slide_can_opt_out(self):
        s = self.spec("x")
        s["slides"][0]["chrome"] = False
        bd.apply_spec_defaults(s, TEMPLATE)
        self.assertEqual(s["slides"][0]["figures"], [])

    def test_chrome_is_neither_content_nor_a_picture(self):
        s = {"density": "print", "slides": [
            {"layout": "TITLE_ONLY", "title": "t", "tracker": "x"}]}
        bd.apply_spec_defaults(s, TEMPLATE)
        blocking, _ = visual_density.audit_split(s)
        self.assertEqual(blocking, [])


class DensityTest(unittest.TestCase):
    def test_a_print_summary_page_runs_longer(self):
        body = "あ" * 900
        page = {"layout": "TITLE_ONLY", "title": "t", "textOnly": "summary",
                "figures": [{"type": "lead_in", "x": 0, "y": 0, "w": 1, "text": body}]}
        blocking, _ = visual_density.audit_split({"density": "print", "slides": [page]})
        self.assertEqual(blocking, [])
        blocking, _ = visual_density.audit_split(
            {"density": "presentation", "slides": [copy.deepcopy(page)]})
        self.assertTrue(blocking)

    def test_no_kicker_advice_for_a_read_alone_deck(self):
        pages = [{"layout": "TITLE_ONLY", "title": "t", "figures": [
            {"type": "vbars", "x": 0, "y": 0, "w": 1, "h": 1, "items": []},
            {"type": "so_what", "x": 0, "y": 0, "w": 1, "h": 1, "text": "x"}]}
            for _ in range(6)]
        _, advice = visual_density.audit_split({"density": "print", "slides": pages})
        self.assertEqual(advice, [])
        _, advice = visual_density.audit_split({"slides": copy.deepcopy(pages)})
        self.assertTrue(advice)


class SummaryListTest(unittest.TestCase):
    def test_bold_conclusions_over_their_support(self):
        c = canvas()
        c.bullet_list(0.5, 1.4, 9, [["Conclusion A", ["a1", "a2"]],
                                    ["Conclusion B", ["b1"]]], bold_top=True)
        reqs = c.deck.requests
        text = [r["insertText"]["text"] for r in reqs if "insertText" in r][0]
        self.assertEqual(text, "Conclusion A\n\ta1\n\ta2\nConclusion B\n\tb1")
        bold = [r["updateTextStyle"]["textRange"] for r in reqs
                if r.get("updateTextStyle", {}).get("fields") == "bold"]
        self.assertEqual(len(bold), 2)
        gaps = [r for r in reqs if r.get("updateParagraphStyle", {})
                .get("fields") == "spaceAbove"]
        self.assertEqual(len(gaps), 1)

    def test_the_slide_template_renders_on_the_consulting_template(self):
        ex = json.loads((ROOT / "slide-templates" / "read-alone" /
                         "exec-summary-bullets" / "example.json").read_text())
        spec = {"slides": [{"$template": "exec-summary-bullets", "data": ex}]}
        _, problems = bd.expand_slide_templates(spec)
        self.assertEqual(problems, [])
        bd.apply_spec_defaults(spec, TEMPLATE)
        self.assertEqual(bd.validate_figures(spec, TEMPLATE["pageSize"], TEMPLATE), [])
        blocking, _ = visual_density.audit_split(spec)
        self.assertEqual(blocking, [])


class DemoDeckTest(unittest.TestCase):
    def test_the_demo_passes_a_strict_dry_run(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_deck.py"),
             "--spec", str(ROOT / "examples" / "consulting-format-demo.json"),
             "--template", str(ROOT / "templates" / "consulting-16x9.json"),
             "--dry-run", "--strict"],
            capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()


class SlideTemplateAdaptTest(unittest.TestCase):
    """Pages from slide-templates/ become consulting pages (formats/consulting.json)."""

    PAGE = {"layout": "BLANK",
            "$slideTemplate": {"id": "x", "density": "consulting"},
            "figures": [
                {"type": "governing_message", "x": 0.5, "y": 0.42, "w": 9.0,
                 "text": "結論の一文"},
                {"type": "cards", "x": 0.5, "y": 1.0, "w": 9.0, "h": 1.9,
                 "items": [["a", "b"], ["c", "d"]]},
                {"type": "table", "x": 0.5, "y": 3.0, "w": 9.0, "rowH": 0.3,
                 "rows": [["a", "b"]]},
                {"type": "source_note", "x": 0.5, "y": 4.85, "w": 9.0, "source": "s"}]}

    def adapt(self, template):
        spec = {"title": "t", "slides": [copy.deepcopy(self.PAGE)]}
        bd.apply_spec_defaults(spec, template)
        return spec["slides"][0]

    def test_the_title_moves_into_the_title_slot_with_the_furniture(self):
        s = self.adapt(TEMPLATE)
        self.assertEqual((s["layout"], s["title"]), ("TITLE_ONLY", "結論の一文"))
        kinds = [f["type"] for f in s["figures"]]
        self.assertNotIn("governing_message", kinds)
        self.assertIn("rule", kinds)                     # drawn as on any content page

    def test_figures_move_into_the_exhibit_area(self):
        s = self.adapt(TEMPLATE)
        cfg = TEMPLATE["slideTemplates"]
        by = {f["type"]: f for f in s["figures"]}
        self.assertAlmostEqual(by["cards"]["y"], cfg["to"][0], places=3)
        k = (cfg["to"][1] - cfg["to"][0]) / (cfg["from"][1] - cfg["from"][0])
        self.assertAlmostEqual(by["cards"]["h"], round(1.9 * k, 3))
        self.assertAlmostEqual(by["table"]["rowH"], round(0.3 * k, 3))
        self.assertEqual(by["source_note"]["y"], cfg["sourceY"])
        self.assertIs(by["source_note"]["rule"], False)

    def test_it_runs_once(self):
        spec = {"title": "t", "slides": [copy.deepcopy(self.PAGE)]}
        bd.apply_spec_defaults(spec, TEMPLATE)
        once = copy.deepcopy(spec)
        bd.apply_spec_defaults(spec, TEMPLATE)
        self.assertEqual(spec, once)

    def test_other_templates_leave_the_page_as_it_is(self):
        s = self.adapt(BLANK)
        self.assertEqual(s["layout"], "BLANK")
        self.assertEqual(s["figures"][0]["type"], "governing_message")

    def test_a_page_rendered_for_another_density_is_named(self):
        page = copy.deepcopy(self.PAGE)
        page["$slideTemplate"]["density"] = "print"
        spec = {"title": "t", "slides": [page]}
        notes = bd.apply_spec_defaults(spec, TEMPLATE)
        self.assertTrue(any("--density consulting" in n for n in notes), notes)


class ConsultingDensityTest(unittest.TestCase):
    def test_a_missing_consulting_branch_falls_back_to_print(self):
        import slide_templates as st
        node = {"size": {"$density": {"print": 9, "presentation": 11}}}
        self.assertEqual(st.resolve_density(node, "consulting"), {"size": 9})
        node["size"]["$density"]["consulting"] = 8
        self.assertEqual(st.resolve_density(node, "consulting"), {"size": 8})
        self.assertEqual(st.resolve_density(node, "presentation"), {"size": 11})

    def test_an_unknown_branch_is_refused(self):
        import slide_templates as st
        with self.assertRaises(st.SlideTemplateError):
            st.resolve_density({"v": {"$density": {"print": 1, "presentation": 2,
                                                   "poster": 3}}}, "print")

    def test_parts_take_the_consulting_look_only_there(self):
        c = canvas()
        c.so_what(0.5, 1.5, 4, 1.2, "示唆の本文")
        self.assertEqual(fills(c), [c.P.surface.upper()])   # one flat panel, no bar
        b = canvas(BLANK)
        b.so_what(0.5, 1.5, 4, 1.2, "示唆の本文")
        self.assertEqual(len(fills(b)), 2)                   # panel and its bar


class CharLimitTest(unittest.TestCase):
    PAGE = {"layout": "TITLE_ONLY", "title": "x", "figures": [
        {"type": "table", "x": 0.5, "y": 1.4, "w": 9,
         "rows": [["あ" * 100, "い" * 100], ["う" * 100, "え" * 100]]}]}

    def wordy(self, template):
        spec = {"title": "t", "density": "print", "slides": [copy.deepcopy(self.PAGE)]}
        bd.apply_spec_defaults(spec, template)
        blocking, _ = visual_density.audit_split(spec)
        return [b for b in blocking if "characters of text" in b]

    def test_the_consulting_page_holds_more_words_than_print(self):
        self.assertEqual(self.wordy(TEMPLATE), [])            # 400 < 480

    def test_print_elsewhere_keeps_its_cap(self):
        self.assertTrue(self.wordy(BLANK))                     # 400 > 320


class TableHeightTest(unittest.TestCase):
    """A table is as tall as Slides draws it, not as tall as it was asked to be."""

    def test_rows_never_shrink_below_their_text(self):
        c = canvas(BLANK)
        bottom = c.table(0.5, 1.0, 6, ["a", "b"], [["x", "y"]] * 5,
                         row_h=0.2, header_h=0.2, size=8)
        # 6 rows at the 8pt floor (≈0.336in), not 6 × 0.2
        self.assertAlmostEqual(bottom - 1.0, 6 * bd.min_table_row_h(8), places=2)

    def test_a_wrapped_cell_makes_its_row_taller(self):
        c = canvas(BLANK)
        one = c.table(0.5, 1.0, 3, ["a"], [["短い"]], size=8) - 1.0
        two = c.table(0.5, 1.0, 3, ["a"], [["長" * 60]], size=8) - 1.0
        self.assertGreater(two - one, 0.25)          # two more lines at 8pt

    def test_text_under_a_long_table_is_reported(self):
        c = canvas(BLANK)
        c.table(0.5, 1.0, 9, ["a", "b"], [["x", "y"]] * 10, row_h=0.2, size=8)
        c.label(0.5, 4.0, 8, 0.25, "出典: サンプル", size=7)
        self.assertTrue(any("table" in m for m in c.audit_overlaps()))

    def test_text_clear_of_a_table_is_not(self):
        c = canvas(BLANK)
        bottom = c.table(0.5, 1.0, 9, ["a", "b"], [["x", "y"]] * 3, size=8)
        c.label(0.5, bottom + 0.1, 8, 0.25, "出典: サンプル", size=7)
        self.assertFalse(any("table" in m for m in c.audit_overlaps()))


class TitleWidowTest(unittest.TestCase):
    LAYOUT = TEMPLATE["layouts"][TEMPLATE.get("roles", {}).get("TITLE_ONLY", "TITLE_ONLY")]

    def tail(self, text):
        fit, _ = bd.fit_slot(self.LAYOUT, "TITLE", text)
        return bd.title_widow(self.LAYOUT, "TITLE", text, fit)

    def test_one_character_left_over_is_caught(self):
        # 33.5em fits one line in the consulting title; the "る" falls onto line 2
        self.assertEqual(self.tail("月次締め遅延の原因仮説は 4 系統 15 項目。転記と承認の検証から着手する"),
                         "る")

    def test_a_one_line_title_passes(self):
        self.assertIsNone(self.tail("月次締め遅延の原因は 4 系統に整理できる"))

    def test_a_real_second_line_passes(self):
        self.assertIsNone(self.tail(
            "月次締め遅延の原因仮説は 4 系統 15 項目。転記と承認の検証から、来月の締めまでに着手する"))


class TitleFaceTest(unittest.TestCase):
    """M PLUS 1p sets digits and spaces wider: a title that fits in Noto Sans JP
    can wrap in it (measured on the Scalar-coloured consulting template)."""
    TEXT = "平均 MMI 50.8%。分割できるモジュールはなく、2 つが平均を押し下げる"

    def tail(self, path):
        tpl = bd.load_template(str(ROOT / "templates" / path))
        layout = tpl["layouts"][tpl["roles"]["TITLE_ONLY"]]
        fit, _ = bd.fit_slot(layout, "TITLE", self.TEXT)
        return bd.title_widow(layout, "TITLE", self.TEXT, fit)

    def test_wraps_in_m_plus_1p(self):
        self.assertEqual(self.tail("consulting-scalar-16x9.json"), "る")

    def test_fits_in_noto_sans_jp(self):
        self.assertIsNone(self.tail("consulting-16x9.json"))
