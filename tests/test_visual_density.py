from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import visual_density as vd  # noqa: E402
from unittest.mock import MagicMock  # noqa: E402

from diagrams import Canvas  # noqa: E402


def page(*figs, title="結論を一文で言う", layout="TITLE_ONLY"):
    return {"layout": layout, "title": title, "figures": list(figs)}


def lead(text="導入"):
    return {"type": "lead_in", "x": 0.5, "y": 0.8, "w": 9, "text": text}


FLOW = {"type": "flow", "x": 0.5, "y": 1.5, "w": 9, "steps": ["A", "B"]}


class PicturePerPageTest(unittest.TestCase):
    def test_each_page_without_a_picture_is_blocking(self):
        blocking, advice = vd.audit_split(
            {"slides": [page(lead()), page(lead(), FLOW), page(lead())]})
        self.assertEqual(len(blocking), 2)
        self.assertIn("slides[0]", blocking[0])
        self.assertIn("slides[2]", blocking[1])
        self.assertEqual(advice, [])

    def test_structural_pages_and_deck_maps_need_no_picture(self):
        storyline = page({"type": "storyline", "titles": ["a", "b"]})
        deck = {"slides": [page(layout="SECTION"), storyline,
                           page(lead(), FLOW)]}
        self.assertEqual(vd.audit(deck), [])

    def test_a_comparison_table_counts_as_a_picture(self):
        table = {"type": "table", "x": 0.5, "y": 1, "w": 9,
                 "headers": ["", "今", "導入後"],
                 "rows": [["速度", "遅い", "速い"], ["費用", "高い", "低い"]]}
        self.assertEqual(vd.audit({"slides": [page(table)]}), [])

    def test_text_only_with_a_reason_is_spared(self):
        text = dict(page(lead()), textOnly="用語の定義")
        self.assertEqual(vd.audit({"slides": [text]}), [])

    def test_text_only_without_a_reason_is_blocking(self):
        for reason in ("", "  ", True):
            with self.subTest(reason=reason):
                blocking, _ = vd.audit_split(
                    {"slides": [dict(page(lead()), textOnly=reason)]})
                self.assertEqual(len(blocking), 1)
                self.assertIn("textOnly", blocking[0])

    def test_text_only_keeps_the_word_limit(self):
        text = dict(page(lead("あ" * 300)), textOnly="定義")
        blocking, _ = vd.audit_split({"slides": [text]})
        self.assertEqual(len(blocking), 1)

    def test_visual_first_false_turns_findings_into_advice(self):
        deck = {"visualFirst": False, "slides": [page(lead())]}
        blocking, advice = vd.audit_split(deck)
        self.assertEqual(blocking, [])
        self.assertEqual(len(advice), 1)

    def test_cards_with_icons_count_as_a_picture(self):
        cards = {"type": "cards", "items": [["a", "b"]], "icons": ["lock"]}
        bare = {"type": "cards", "items": [["a", "b"]]}
        self.assertTrue(vd.is_picture(cards))
        self.assertFalse(vd.is_picture(bare))


class WordsTest(unittest.TestCase):
    def test_limit_follows_density(self):
        text = "あ" * 180
        slide = page(lead(text), FLOW)
        self.assertEqual(vd.audit({"slides": [slide]}), [])
        self.assertEqual(len(vd.audit({"density": "presentation",
                                       "slides": [slide]})), 1)

    def test_labels_inside_a_picture_are_not_prose(self):
        chart = {"type": "vbars", "labels": ["一月" * 100], "values": [1]}
        self.assertLess(vd.page_width(page(chart)), 20)


class TableTest(unittest.TestCase):
    def test_item_description_table_is_reported(self):
        rows = [["項目", "これは説明の文章として十分に長い一文です"]] * 3
        table = {"type": "table", "headers": ["項目", "説明"], "rows": rows}
        found = vd.audit({"slides": [page(table, FLOW)]})
        self.assertEqual(len(found), 1)
        self.assertIn("3", found[0])

    def test_short_or_wide_tables_are_not(self):
        short = {"type": "table", "rows": [["A", "1"]] * 4}
        wide = {"type": "table", "rows": [["A", "長い説明の文章がここに入ります", "x"]] * 4}
        for t in (short, wide):
            self.assertEqual(vd.audit({"slides": [page(t, FLOW)]}), [])


    def test_numbered_lists_are_not(self):
        rows = [[str(i), "これは説明の文章として十分に長い一文です"] for i in range(1, 5)]
        table = {"type": "table", "headers": ["#", "気をつけること"], "rows": rows}
        self.assertEqual(vd.audit({"slides": [page(table, FLOW)]}), [])


class SummaryTest(unittest.TestCase):
    def test_many_wordy_pages_are_summed_up_on_one_line(self):
        deck = {"slides": [page(lead("あ" * 300), FLOW) for _ in range(8)]}
        found = vd.audit(deck)
        self.assertEqual(len(found), 1)
        self.assertIn("1, 2, 3", found[0])

    def test_many_bare_pages_are_summed_up_on_one_line(self):
        found = vd.audit({"slides": [page(lead()) for _ in range(8)]})
        self.assertEqual(len(found), 1)
        self.assertIn("1, 2, 3", found[0])

    def test_a_few_are_listed_one_by_one(self):
        deck = {"slides": [page(lead("あ" * 300), FLOW) for _ in range(3)]}
        self.assertEqual(len(vd.audit(deck)), 3)


class KickerTest(unittest.TestCase):
    def test_kickers_on_most_pages_are_reported(self):
        kick = {"type": "so_what", "text": "示唆"}
        deck = {"slides": [page(FLOW, kick) for _ in range(5)]}
        self.assertEqual(len(vd.audit(deck)), 1)


def canvas():
    deck = MagicMock()
    deck.requests = []
    return Canvas(deck, "s1", {"colors": {}})


class CardIconTest(unittest.TestCase):
    def heading_y(self, **kw):
        d = canvas()
        icons, labels = [], {}
        d.icon = lambda name, x, y, size, **k: icons.append((name, y)) or y + size
        orig = d.label
        d.label = lambda x, y, w, h, text, **k: labels.setdefault(text, y) or orig(
            x, y, w, h, text, **k)
        d.cards(0.5, 1.0, 9, 2.0, [("ガバナンス", "本文"), ("業務", "本文")], **kw)
        return icons, labels["ガバナンス"]

    def test_icons_draw_above_and_push_the_heading_down(self):
        icons, with_y = self.heading_y(icons=["lock", None])
        _, bare_y = self.heading_y()
        self.assertEqual([n for n, _ in icons], ["lock"])
        self.assertLess(icons[0][1], with_y)
        self.assertGreater(with_y, bare_y)

    def test_icon_count_must_match(self):
        with self.assertRaises(ValueError):
            canvas().cards(0.5, 1.0, 9, 2.0, [("a", "b")], icons=["lock", "gear"])


class StrictBuildTest(unittest.TestCase):
    """build_deck --strict fails a new deck on a page with no picture."""

    def run_build(self, spec: dict, *extra: str) -> int:
        import contextlib, io, json, tempfile
        import build_deck as bd
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False)
        argv = sys.argv
        sys.argv = ["build_deck.py", "--spec", f.name, "--dry-run",
                    "--strict", *extra]
        try:
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                return bd.main()
        finally:
            sys.argv = argv
            Path(f.name).unlink()

    def spec(self, **extra) -> dict:
        return {"title": "t", **extra, "slides": [
            {"layout": "TITLE_ONLY", "title": "結論を一文で言う",
             "figures": [lead("文字だけのページ")]}]}

    def test_a_new_deck_fails(self):
        self.assertEqual(self.run_build(self.spec()), 1)

    def test_a_text_deck_on_request_passes(self):
        self.assertEqual(self.run_build(self.spec(visualFirst=False)), 0)

    def test_replacing_pages_in_an_existing_deck_only_advises(self):
        tpl = str(ROOT / "templates" / "scalar-fy27.json")
        self.assertEqual(self.run_build(self.spec(), "--template", tpl,
                                        "--into", "deck-id"), 0)


if __name__ == "__main__":
    unittest.main()
