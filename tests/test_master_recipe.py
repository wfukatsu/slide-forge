"""A master built from a recipe (templates/recipes/), and the checks the
recipe-built templates rely on: the footer audit, where an adapted page puts
its source note, and a page number that fits its total."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_deck as bd  # noqa: E402
import master_recipe  # noqa: E402
from diagrams import Canvas  # noqa: E402

RECIPE = ROOT / "templates" / "recipes" / "scalar-technical.json"
CONSULTING = ROOT / "templates" / "consulting-scalar-technical.json"


class RecipeBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
        cls.tmp = tempfile.TemporaryDirectory()
        out = master_recipe.build(cls.recipe, Path(cls.tmp.name) / "m.pptx")
        cls.zip = zipfile.ZipFile(out)
        cls.names = set(cls.zip.namelist())

    @classmethod
    def tearDownClass(cls):
        cls.zip.close()
        cls.tmp.cleanup()

    def test_one_layout_part_per_recipe_layout(self):
        layouts = [n for n in self.names
                   if n.startswith("ppt/slideLayouts/slideLayout") and n.endswith(".xml")]
        self.assertEqual(len(layouts), len(self.recipe["layouts"]))
        self.assertGreaterEqual(len(layouts), 21)   # 19 from the master + 2 consulting

    def test_parts_a_converter_needs(self):
        for part in ("[Content_Types].xml", "ppt/presentation.xml",
                     "ppt/slideMasters/slideMaster1.xml", "ppt/theme/theme1.xml"):
            self.assertIn(part, self.names)

    def test_layout_names_survive(self):
        xml = "".join(self.zip.read(n).decode("utf-8") for n in self.names
                      if n.startswith("ppt/slideLayouts/slideLayout") and n.endswith(".xml"))
        for layout in self.recipe["layouts"]:
            self.assertIn(f'name="{layout["name"]}"', xml)

    def test_text_insets_are_zero(self):
        # The source master draws text without inset; a default inset moves
        # every line about 0.09in right and 0.04in down
        self.assertEqual(master_recipe.INSET, (0.0, 0.0, 0.0, 0.0))
        master = self.zip.read("ppt/slideMasters/slideMaster1.xml").decode("utf-8")
        self.assertIn('lIns="0"', master)

    def test_recipe_names_no_source_deck(self):
        # The source deck is internal: a recipe records its look, never its ID
        text = RECIPE.read_text(encoding="utf-8")
        self.assertNotIn("presentationId", text)
        self.assertNotIn("docs.google.com", text)


class HandSetKeys(unittest.TestCase):
    def test_subtitle_slots_match_scalar_fy27(self):
        # Same layouts as Scalar FY27: a cover, section or closing subtitle
        # goes to the same body placeholder on both masters
        fy27 = json.loads((ROOT / "templates" / "scalar-fy27.json").read_text(encoding="utf-8"))
        for name in ("scalar-technical", "consulting-scalar-technical"):
            tpl = json.loads((ROOT / "templates" / f"{name}.json").read_text(encoding="utf-8"))
            for key in ("L_01", "L_02", "L_17"):
                self.assertEqual(tpl["layouts"][key].get("subtitleSlot"),
                                 fy27["layouts"][key]["subtitleSlot"], (name, key))

    def test_register_keeps_hand_set_layout_keys(self):
        import subprocess
        from unittest import mock
        fresh = {"presentationId": "new", "layouts": {"L_01": {"layoutId": "x", "placeholders": []}}}
        with tempfile.TemporaryDirectory() as tmp:
            tpl = Path(tmp) / "t.json"
            tpl.write_text(json.dumps({"roles": {"COVER": "L_01"}, "layouts": {
                "L_01": {"layoutId": "old", "subtitleSlot": "BODY#2"}}}), encoding="utf-8")

            def fake_run(cmd, **kw):
                Path(cmd[cmd.index("--emit") + 1]).write_text(json.dumps(fresh), encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0)
            with mock.patch("subprocess.run", fake_run):
                problems = master_recipe.register("new", [str(tpl)])
            out = json.loads(tpl.read_text(encoding="utf-8"))
        self.assertEqual(problems, [])
        self.assertEqual(out["layouts"]["L_01"]["layoutId"], "x")
        self.assertEqual(out["layouts"]["L_01"]["subtitleSlot"], "BODY#2")


class FooterAudit(unittest.TestCase):
    def setUp(self):
        self.template = bd.load_template(str(CONSULTING))
        self.canvas = Canvas(bd._StubDeck(), "slide", self.template)

    def logo(self):
        return next(d for d in self.template["masterDecorations"] if d.get("type") == "image")

    def test_box_on_the_logo_is_reported(self):
        d = self.logo()
        self.canvas.shape(d["x"], d["y"] - 0.2, 2.0, 0.4, fill="#004266")
        out = bd.audit_master_marks(self.canvas, self.template, "CONTENT")
        self.assertEqual(len(out), 1)

    def test_box_above_the_footer_passes(self):
        self.canvas.shape(0.5, 1.3, 4.0, 3.0, fill="#004266")
        self.assertEqual(bd.audit_master_marks(self.canvas, self.template, "CONTENT"), [])

    def test_layout_with_its_own_logo_is_skipped(self):
        d = self.logo()
        self.canvas.shape(d["x"], d["y"], 2.0, 0.4, fill="#004266")
        self.assertEqual(bd.audit_master_marks(self.canvas, self.template, "COVER"), [])


class AdaptedSourceNote(unittest.TestCase):
    def page(self, y):
        return {"slides": [{"layout": "BLANK", "figures": [
            {"type": "governing_message", "text": "T"},
            {"type": "source_note", "text": "Source", "x": 0.4, "y": y, "w": 9.0}]}]}

    def note_y(self, y):
        template = bd.load_template(str(CONSULTING))
        spec = self.page(y)
        bd._adapt_slide_templates(spec, template)
        return spec["slides"][0]["figures"][0]["y"]

    def test_one_line_note_goes_to_the_source_line(self):
        cfg = bd.load_template(str(CONSULTING))["slideTemplates"]
        self.assertEqual(self.note_y(4.95), cfg["sourceY"])

    def test_lifted_note_keeps_its_lift(self):
        cfg = bd.load_template(str(CONSULTING))["slideTemplates"]
        self.assertLess(self.note_y(4.5), cfg["sourceY"])


class PageNumberWidth(unittest.TestCase):
    def test_three_digit_total_fits_one_line(self):
        deck = bd._StubDeck()
        deck.template = {"pageNumber": {"format": "{n} / {total}", "fontSize": 7}}
        deck.kept_slides = 0
        deck._added = [{}] * 117
        deck.requests = []
        n = 0
        deck._next_id = lambda prefix: f"{prefix}{n}"
        geo = {"x": 9.2222, "y": 5.3889, "w": 0.6111, "h": 0.1389}
        entry = {"slideId": "s", "layout": {"hasPageNumber": True,
                                            "elements": {"slideNumber": geo}}}
        bd.TemplateDeck._add_page_number(deck, entry, 117, deck.template["pageNumber"])
        shape = deck.requests[0]["createShape"]["elementProperties"]
        width = shape["size"]["width"]["magnitude"] / 914400
        left = shape["transform"]["translateX"] / 914400
        self.assertGreaterEqual(width, len("117 / 117") * 7 * 0.6 / 72 + 0.2)
        self.assertAlmostEqual(left + width, geo["x"] + geo["w"], places=3)


if __name__ == "__main__":
    unittest.main()
