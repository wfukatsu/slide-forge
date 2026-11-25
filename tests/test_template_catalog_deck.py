from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_template_catalog_deck as cat  # noqa: E402
import visual_density as vd  # noqa: E402


class CatalogDeckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deck = cat.build("analysis")

    def pages(self, suffix):
        return [s for s in self.deck["slides"] if str(s.get("title", "")).endswith(suffix)]

    def test_catalog_is_held_to_print_density(self):
        self.assertEqual(self.deck["density"], "print")

    def test_usage_page_is_pictogram_cards(self):
        for s in self.pages("答える問いと向く場面"):
            kinds = [f["type"] for f in s["figures"]]
            self.assertNotIn("table", kinds)
            cards = next(f for f in s["figures"] if f["type"] == "cards")
            self.assertTrue(vd.is_picture(cards))

    def test_no_repeated_kicker_or_lead_in(self):
        for s in self.pages("こう頼めば出てきます"):
            self.assertNotIn("so_what", [f["type"] for f in s["figures"]])
        for s in self.pages("壊れる典型的な使い方"):
            self.assertNotIn("lead_in", [f["type"] for f in s["figures"]])

    def test_no_item_description_table_advice(self):
        found = [m for m in vd.audit(self.deck) if "two-column" in m]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
