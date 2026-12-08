from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_deck as bd  # noqa: E402
import list_templates  # noqa: E402


def template(subtitle_slot: str | None = "BODY#2") -> dict:
    """A cover whose subtitle line is a BODY box, like scalar-fy27's."""
    cover = {
        "layoutId": "cover",
        "displayName": "01 表紙",
        "placeholders": ["BODY", "BODY#1", "TITLE", "BODY#2", "BODY#3"],
        "elements": {name: {"x": 0.7, "y": 1.0 + i, "w": 8.0, "h": 0.5}
                     for i, name in enumerate(
                         ["body", "body#1", "title", "body#2", "body#3"])},
    }
    if subtitle_slot:
        cover["subtitleSlot"] = subtitle_slot
    return {"name": "t", "roles": {"COVER": "L_01"},
            "layouts": {"L_01": cover}}


def cover(**fields) -> dict:
    return {"slides": [{"layout": "COVER", "title": "表紙", **fields}]}


class SubtitleSlotTest(unittest.TestCase):
    def test_subtitle_goes_to_the_named_body_slot(self):
        tpl = template()
        self.assertEqual(bd.subtitle_slot(tpl["layouts"]["L_01"]), "BODY#2")
        self.assertEqual(bd.validate_spec(tpl, cover(subtitle="副題")), [])

    def test_without_the_mapping_a_subtitle_is_still_an_error(self):
        problems = bd.validate_spec(template(None), cover(subtitle="副題"))
        self.assertEqual(len(problems), 1)
        self.assertIn("SUBTITLE", problems[0])

    def test_a_real_subtitle_placeholder_wins(self):
        layout = {"placeholders": ["TITLE", "SUBTITLE", "BODY"],
                  "subtitleSlot": "BODY"}
        self.assertEqual(bd.subtitle_slot(layout), "SUBTITLE")

    def test_subtitle_and_bodies_cannot_both_fill_the_slot(self):
        spec = cover(subtitle="副題", bodies=["ラベル", "上", "副題も", "日付"])
        problems = bd.validate_spec(template(), spec)
        self.assertEqual(len(problems), 1)
        self.assertIn("BODY#2", problems[0])

    def test_null_in_bodies_leaves_a_slot_empty(self):
        spec = cover(subtitle="副題", bodies=["ラベル", "上", None, "日付"])
        self.assertEqual(bd.validate_spec(template(), spec), [])

    def test_add_slide_writes_the_subtitle_into_the_body_slot(self):
        deck = bd.TemplateDeck(MagicMock(), MagicMock(), "deck", template())
        deck.add_slide("COVER", title="表紙", subtitle="副題",
                       bodies=["ラベル", "上", None, "日付"])
        inserted = {r["insertText"]["objectId"]: r["insertText"]["text"]
                    for r in deck.requests if "insertText" in r}
        sub_ids = [oid for oid, text in inserted.items() if text == "副題"]
        self.assertEqual(len(sub_ids), 1)
        self.assertIn("bodyx2", sub_ids[0])
        self.assertIn("日付", inserted.values())
        self.assertNotIn(None, inserted.values())

    def test_add_slide_refuses_a_double_fill_before_queuing(self):
        deck = bd.TemplateDeck(MagicMock(), MagicMock(), "deck", template())
        with self.assertRaises(ValueError):
            deck.add_slide("COVER", title="表紙", subtitle="副題",
                           bodies=["ラベル", "上", "副題も"])
        self.assertEqual(deck.requests, [])


class DefaultTemplateTest(unittest.TestCase):
    def test_the_default_template_is_registered(self):
        path = Path(list_templates.default_template_path())
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], list_templates.DEFAULT_TEMPLATE)
        for role in ("COVER", "SECTION", "CONTENT", "TITLE_ONLY", "CLOSING"):
            self.assertIn(role, data["roles"])

    def test_into_without_a_template_is_refused(self):
        argv = sys.argv
        sys.argv = ["build_deck.py", "--spec", "x.json", "--into", "abc",
                    "--dry-run"]
        try:
            self.assertEqual(bd.main(), 1)
        finally:
            sys.argv = argv


if __name__ == "__main__":
    unittest.main()
