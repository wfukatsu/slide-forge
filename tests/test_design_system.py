"""Design systems: token reading, compiling into templates, validation."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import design_system as ds  # noqa: E402
from colors import Palette  # noqa: E402


def tokens(**over):
    base = ds.tokens_from(
        {"primary": "#1F3A5F", "text": "#1F2937", "muted": "#6B7280",
         "page": "#FFFFFF", "label": "#0F766E"},
        categorical=["#1F3A5F", "#0F766E", "#B91C1C"],
        sequential=["#1F3A5F", "#8FB3D9"],
        heading="Arial", body={"en": "Arial", "ja": "Noto Sans JP", "default": "Arial"},
        mono="Roboto Mono", font_menu=["Arial", "Noto Sans JP", "Roboto Mono"])
    base.update(over)
    return base


class TokenReadingTest(unittest.TestCase):
    def test_colour_object_and_hex_string_both_read(self):
        self.assertEqual(ds.to_hex(ds.color_token("#1f3a5f")), "#1F3A5F")
        self.assertEqual(ds.to_hex("#abcdef"), "#ABCDEF")
        self.assertEqual(ds.to_hex({"colorSpace": "srgb", "components": [1, 0, 0]}),
                         "#FF0000")
        with self.assertRaises(ValueError):
            ds.to_hex({"colorSpace": "oklch", "components": [0.5, 0.1, 30]})

    def test_curly_and_json_pointer_references_resolve(self):
        t = tokens()
        t["color"]["role"]["title"] = {"$value": "{color.role.primary}"}
        t["color"]["role"]["border"] = {"$value": {"$ref": "#/color/role/muted/$value"}}
        d = ds.DesignSystem(t)
        self.assertEqual(d.roles["title"], "#1F3A5F")
        self.assertEqual(d.roles["border"], "#6B7280")

    def test_circular_and_missing_references_fail(self):
        t = tokens()
        t["color"]["role"]["a"] = {"$value": "{color.role.b}"}
        t["color"]["role"]["b"] = {"$value": "{color.role.a}"}
        with self.assertRaises(ValueError):
            ds.DesignSystem(t)
        t = tokens()
        t["color"]["role"]["a"] = {"$value": "{color.role.nope}"}
        with self.assertRaises(ValueError):
            ds.DesignSystem(t)

    def test_fonts_per_language(self):
        d = ds.DesignSystem(tokens())
        self.assertEqual(d.font("body", "ja"), "Noto Sans JP")
        self.assertEqual(d.font("body", "en"), "Arial")
        self.assertEqual(d.font("body", "fr"), "Arial")
        self.assertEqual(d.font("heading", "ja"), "Arial")
        self.assertEqual(d.mono, "Roboto Mono")

    def test_series_kept_in_numeric_order(self):
        t = tokens()
        cat = t["color"]["series"]["categorical"]
        cat["10"] = {"$value": ds.color_token("#000000")}
        d = ds.DesignSystem(t)
        self.assertEqual(d.categorical[-1], "#000000")


class CompileTest(unittest.TestCase):
    def test_unbound_template_is_returned_untouched(self):
        tpl = {"colors": {"accent5": "#123456"}}
        self.assertIs(ds.compile_template(tpl), tpl)

    def test_consulting_template_compiles_to_its_old_blocks(self):
        tpl = json.loads((ROOT / "templates/consulting-16x9.json").read_text())
        self.assertNotIn("style", tpl)
        out = ds.compile_template(tpl)
        self.assertEqual(out["style"]["palette"], "sequential")
        self.assertEqual(out["style"]["waterfall"], "mono")
        self.assertEqual(out["style"]["highlight"], "#D08C3A")
        self.assertEqual(out["style"]["fonts"]["ja"], "Noto Sans JP")
        self.assertEqual(out["chrome"]["rule"]["y"], 1.24)
        self.assertEqual(out["pageNumber"]["format"], "{n} / {total}")
        self.assertEqual(out["colors"]["accent1"], "#0F766E")
        self.assertIs(ds.compile_template(out), out)      # idempotent

    def test_template_keys_win_over_the_format(self):
        tpl = json.loads((ROOT / "templates/consulting-16x9.json").read_text())
        tpl["chrome"] = {"rule": {"y": 1.3}}
        out = ds.compile_template(tpl)
        self.assertEqual(out["chrome"]["rule"]["y"], 1.3)
        self.assertEqual(out["chrome"]["rule"]["x"], 0.5)

    def test_copy_mode_master_keeps_its_theme(self):
        tpl = {"generationMode": "copy", "designSystem": "consulting-navy",
               "colors": {"accent5": "#2673BB"},
               "layouts": {"L": {"textStyles": {"title": {"fontFamily": "M PLUS 1p"}}}}}
        out = ds.compile_template(tpl)
        self.assertEqual(out["colors"]["accent5"], "#2673BB")
        self.assertEqual(out["layouts"]["L"]["textStyles"]["title"]["fontFamily"],
                         "M PLUS 1p")
        # ...but what the engine draws follows the design system
        self.assertEqual(out["style"]["roles"]["primary"], "#1F3A5F")

    def test_every_template_compiles(self):
        for path in sorted((ROOT / "templates").glob("*.json")):
            tpl = json.loads(path.read_text())
            ds.compile_template(copy.deepcopy(tpl))


class PaletteRolesTest(unittest.TestCase):
    def test_roles_replace_slot_guesses(self):
        p = Palette({"accent5": "#2673BB", "accent1": "#63C045"},
                    {"roles": {"primary": "#1F3A5F", "label": "#0F766E"}})
        self.assertEqual(p.primary, "#1F3A5F")
        self.assertEqual(p.label, "#0F766E")
        self.assertEqual(p.success, "#63C045")

    def test_without_roles_label_is_the_success_slot(self):
        p = Palette({"accent1": "#63C045"})
        self.assertEqual(p.label, "#63C045")
        self.assertEqual(p.onDark, "#FFFFFF")

    def test_categorical_series_from_style(self):
        p = Palette({}, {"categorical": ["#111111", "#222222"]})
        self.assertEqual(p.series(2), ["#111111", "#222222"])


class ValidateTest(unittest.TestCase):
    def test_clean_system_passes(self):
        errors, _ = ds.validate(ds.DesignSystem(tokens()))
        self.assertEqual(errors, [])

    def test_unreadable_text_is_an_error(self):
        t = tokens()
        t["color"]["role"]["text"] = {"$value": ds.color_token("#DDDDDD")}
        errors, _ = ds.validate(ds.DesignSystem(t))
        self.assertTrue(any("text" in e for e in errors))

    def test_missing_role_is_an_error(self):
        t = tokens()
        del t["color"]["role"]["muted"]
        errors, _ = ds.validate(ds.DesignSystem(t))
        self.assertTrue(errors)

    def test_red_green_neighbours_warn(self):
        t = tokens()
        t["color"]["series"]["categorical"] = {
            "1": {"$value": ds.color_token("#D62728")},
            "2": {"$value": ds.color_token("#2CA02C")}}
        _, warnings = ds.validate(ds.DesignSystem(t))
        self.assertTrue(any("ΔE" in w for w in warnings))

    def test_latin_only_japanese_body_warns(self):
        t = tokens()
        t["font"]["body"] = {"default": {"$value": "Arial"}}
        _, warnings = ds.validate(ds.DesignSystem(t))
        self.assertTrue(any("Japanese" in w for w in warnings))

    def test_shipped_design_systems_have_no_errors(self):
        for path in sorted((ROOT / "design-systems").glob("*/design.tokens.json")):
            errors, _ = ds.validate(ds.load(path.parent.name))
            self.assertEqual(errors, [], path.parent.name)


class ToolsTest(unittest.TestCase):
    def test_export_resolves_references(self):
        out = ds.export_dtcg(ds.load("consulting-navy"))
        self.assertIn("hex", out["color"]["role"]["title"]["$value"])

    def test_drift_reports_a_hand_edited_colour(self):
        tpl = ds.compile_template(
            json.loads((ROOT / "templates/consulting-16x9.json").read_text()))
        self.assertEqual(ds.drift(tpl, ds.load("consulting-navy")), [])
        tpl["colors"]["accent5"] = "#000000"
        self.assertTrue(ds.drift(tpl, ds.load("consulting-navy")))

    def test_specimen_spec_passes_the_dry_run(self):
        import build_deck as bd
        spec = ds.specimen_spec("consulting-navy", "en")
        tpl = bd.load_template(str(ROOT / "templates/consulting-16x9.json"))
        bd.apply_spec_defaults(spec, tpl)
        deck = bd.DryRunDeck(tpl)
        deck.lang = "en"
        findings = bd.build_from_spec(deck, spec)
        self.assertEqual([f for f in findings if "outside" in f or "overlap" in f], [])

    def test_drawio_styles_use_the_roles(self):
        styles = ds.drawio_styles(ds.load("consulting-navy"), "en")
        self.assertIn("strokeColor=#1F3A5F", styles["node"])
        self.assertIn("fontFamily=Arial", styles["edge"])


class TemplateForgeTest(unittest.TestCase):
    def test_preset_resolves_to_brand_values(self):
        import build_template as bt
        spec = json.loads((ROOT / "templates/presets/navy-consulting.json").read_text())
        bt.apply_design_system(spec)
        self.assertEqual(spec["brand"]["colors"]["primary"], "#1E3A5F")
        self.assertEqual(spec["brand"]["colors"]["accent"], "#0D9488")
        self.assertEqual(spec["brand"]["fonts"]["heading"], "Noto Sans JP")

    def test_spreadsheet_charts_follow_the_design_system(self):
        import build_model as bm
        colors, font = bm._design_system_defaults({"designSystem": "consulting-navy",
                                                   "lang": "en"})
        self.assertEqual(colors[0], "#1F3A5F")
        self.assertEqual(font, "Arial")
        self.assertEqual(bm._design_system_defaults({}), (None, None))


class AccountGraphTest(unittest.TestCase):
    def test_design_system_repaints_the_graph(self):
        import importlib
        import build_account_graph as bag
        bag = importlib.reload(bag)
        self.assertEqual(bag.TIER_STROKE["goal"], "#B85450")      # default kept
        bag.use_design_system("scalar-fy27")
        self.assertEqual(bag.TIER_STROKE["goal"], ds.load("scalar-fy27").roles["primary"])
        self.assertEqual(bag.LINE, ds.load("scalar-fy27").roles["muted"])
        importlib.reload(bag)                                      # leave it clean


if __name__ == "__main__":
    unittest.main()
