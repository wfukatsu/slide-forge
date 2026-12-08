from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import _text  # noqa: E402
from diagrams import Canvas  # noqa: E402


def canvas():
    deck = MagicMock()
    deck.requests = []
    return Canvas(deck, "s1", {"colors": {}})


class WrapPhrasesTest(unittest.TestCase):
    def test_number_and_unit_stay_together(self):
        out = _text.wrap_phrases("月 400 時間（年 4,800 時間）", 2.0, 14)
        self.assertTrue(any("年 4,800 時間）" in ln for ln in out.split("\n")))

    def test_breaks_after_particle(self):
        out = _text.wrap_phrases("利用ルールと入力データの基準を定める", 2.0, 15)
        self.assertIn("\n", out)
        self.assertEqual(out.replace("\n", ""), "利用ルールと入力データの基準を定める")
        self.assertFalse(out.split("\n")[1].startswith(("ル", "タ")))

    def test_last_line_is_not_a_lone_word(self):
        self.assertEqual(_text.wrap_phrases("利用ルールと入力データの基準を定める", 1.6, 12),
                         "利用ルールと\n入力データの\n基準を定める")
        self.assertEqual(_text.wrap_phrases("全社員研修と部門ごとの推進役を置く", 2.0, 12),
                         "全社員研修と部門ごとの\n推進役を置く")

    def test_breaks_after_two_character_particle(self):
        out = _text.wrap_phrases("問い合わせ対応と文書検索から始める", 1.2, 12)
        self.assertIn("文書検索から\n始める", out)

    def test_particle_stays_with_closing_bracket(self):
        out = _text.wrap_phrases("月 400 時間（年 4,800 時間）を削減する", 1.6, 12)
        self.assertFalse(any(ln.startswith("を") for ln in out.split("\n")))

    def test_unchanged_when_fitting_latin_or_manual(self):
        self.assertEqual(_text.wrap_phrases("短い文", 3.0, 12), "短い文")
        self.assertEqual(_text.wrap_phrases("a long latin text " * 5, 1.0, 12),
                         "a long latin text " * 5)
        self.assertEqual(_text.wrap_phrases("手動の\n改行", 0.3, 12), "手動の\n改行")


class PhraseWrapEverywhereTest(unittest.TestCase):
    def test_too_long_phrase_splits_where_kanji_follows_hiragana(self):
        def pieces(s):
            return [p for p, _ in _text._split_long(s)]
        self.assertEqual(pieces("公開し影響コンシューマを"), ["公開し", "影響コンシューマを"])
        self.assertEqual(pieces("お客様の声を"), ["お客様の", "声を"])
        self.assertEqual(pieces("ペインポイントがあるかを"), ["ペインポイントが", "あるかを"])
        self.assertEqual(pieces("定価→値引"), ["定価→", "値引"])

    def test_a_compound_is_split_only_as_a_last_resort(self):
        out = _text.wrap_phrases(
            "業界の競争構造を 5 つの力（業界内競争・新規参入・代替品・買い手・売り手）で評価する",
            1.66, 10.5)
        self.assertNotIn("売り\n手", out)

    def test_label_breaks_between_phrases(self):
        d = canvas()
        oid = d.label(0.5, 1.0, 1.6, 0.8, "利用ルールと入力データの基準を定める", size=12)
        self.assertEqual(d.texts[oid]["text"], "利用ルールと\n入力データの\n基準を定める")

    def test_left_to_slides_when_the_box_has_no_room(self):
        d = canvas()
        oid = d.label(0.5, 1.0, 2.2, 0.25, "利用ルールと入力データの基準を定める", size=12,
                      text_fit="none")
        self.assertNotIn("\n", d.texts[oid]["text"])

    def test_lists_and_switch_off_are_untouched(self):
        d = canvas()
        oid = d.label(0.5, 1.0, 1.6, 1.5, "利用ルールと入力データの基準を定める\n短い項目",
                      size=12, bullets=0)
        self.assertEqual(d.texts[oid]["text"].count("\n"), 1)
        d.PHRASE_WRAP = False
        oid = d.label(0.5, 1.0, 1.6, 0.8, "利用ルールと入力データの基準を定める", size=12)
        self.assertNotIn("\n", d.texts[oid]["text"])


class CardsFitHeightTest(unittest.TestCase):
    def test_shrinks_only_when_asked(self):
        items = [("見出し", "短い本文")] * 3
        self.assertEqual(canvas().cards(0.5, 1.0, 9.0, 3.0, items), 4.0)
        self.assertLess(canvas().cards(0.5, 1.0, 9.0, 3.0, items, fit_height=True), 2.0)

    def test_never_grows_past_h(self):
        items = [("見出し", "長い本文を入れる " * 20)]
        self.assertEqual(canvas().cards(0.5, 1.0, 3.0, 1.0, items, fit_height=True), 2.0)


class CombochartTest(unittest.TestCase):
    def test_draws_and_returns_bottom(self):
        self.assertEqual(canvas().combochart(
            0.5, 1.0, 9.0, 3.0, ["1", "2"], ("受注", [100, 160]),
            ("p95", [420, 740]), line_unit="ms"), 4.0)

    def test_legend_follows_text_language_not_cli(self):
        d = canvas()
        seen = []
        d._legend_row = lambda x, y, w, entries, **kw: seen.extend(n for n, _ in entries)
        d.combochart(0.5, 1, 9, 3, ["1", "2"], ("受注", [1, 2]), ("p95", [1, 2]))
        self.assertEqual(seen, ["受注（左軸）", "p95 (right axis)"])

    def test_rejects_negative_and_length_mismatch(self):
        with self.assertRaises(ValueError):
            canvas().combochart(0.5, 1, 9, 3, ["1", "2"], ("a", [1, -1]), ("b", [1, 2]))
        with self.assertRaises(ValueError):
            canvas().combochart(0.5, 1, 9, 3, ["1", "2"], ("a", [1]), ("b", [1, 2]))


if __name__ == "__main__":
    unittest.main()
