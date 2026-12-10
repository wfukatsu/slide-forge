from __future__ import annotations

import copy
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_sources  # noqa: E402
import evidence as ev  # noqa: E402
import storyline_audit as sa  # noqa: E402
import verify_sources as vs  # noqa: E402

DEMO = ROOT / "examples" / "evidence-demo.json"
TODAY = dt.date(2026, 12, 10)


def demo() -> dict:
    return json.loads(DEMO.read_text(encoding="utf-8"))


def base(*slides, points=None, srcs=None, **top) -> dict:
    return {"title": "t", "lang": "ja",
            "sources": srcs if srcs is not None else [
                {"id": "s1", "title": "統計", "publisher": "架空統計局",
                 "url": "https://example.org/stat", "accessed": "2026-12-01",
                 "published": "2026", "tier": "T1"}],
            "dataPoints": points if points is not None else [
                {"id": "a", "label": "A", "value": 1200, "sourceId": "s1",
                 "excerpt": "合計 1,200 社", "locator": "表 1"},
                {"id": "b", "label": "B", "value": 300, "sourceId": "s1",
                 "excerpt": "うち 300 社", "locator": "表 1"},
                {"id": "share", "label": "割合", "value": 25, "suffix": "%",
                 "calc": "{b}/{a}*100"}],
            "slides": list(slides), **top}


def slide(title="対象は市場の一部にとどまる", figures=None, **extra) -> dict:
    s = {"layout": "TITLE_ONLY", "title": title, **extra}
    if figures is not None:
        s["figures"] = figures
    return s


NOTE = {"type": "source_note", "x": 0.5, "y": 4.8, "w": 9, "source": "auto"}


class StructureTest(unittest.TestCase):
    def test_a_spec_without_evidence_is_left_alone(self):
        spec = {"title": "t", "slides": [slide(title="売上は120億円")]}
        self.assertEqual(ev.check_spec(spec), [])
        self.assertEqual(ev.audit_split(spec), ([], []))
        self.assertIs(ev.substitute(spec), spec)

    def test_a_token_without_data_points_is_a_problem(self):
        spec = {"title": "t", "slides": [slide(title="{{dp:x}}が伸びる")]}
        self.assertEqual(len(ev.check_spec(spec)), 1)

    def test_unknown_references_are_problems(self):
        spec = base(slide(title="{{dp:nope}}が伸びる",
                          figures=[{"type": "vbars", "evidence": ["gone"]}]),
                    points=[{"id": "x", "value": 1, "sourceId": "missing",
                             "excerpt": "1", "locator": "p"},
                            {"id": "y", "value": 2, "calc": "{zzz}*2"}])
        found = " ".join(ev.check_spec(spec))
        for word in ("missing", "zzz", "nope", "gone"):
            self.assertIn(word, found)

    def test_exactly_one_kind(self):
        spec = base(points=[{"id": "x", "value": 1, "sourceId": "s1",
                             "calc": "1+1"}])
        self.assertEqual(len(ev.check_spec(spec)), 1)

    def test_a_calc_must_be_arithmetic_and_acyclic(self):
        spec = base(points=[{"id": "x", "value": 1, "calc": "__import__('os')"}])
        self.assertTrue(ev.check_spec(spec))
        spec = base(points=[{"id": "x", "value": 1, "calc": "{y}+1"},
                            {"id": "y", "value": 1, "calc": "{x}+1"}])
        self.assertTrue(any("→" in p for p in ev.check_spec(spec)))


class AuditTest(unittest.TestCase):
    def blocking(self, spec):
        return ev.audit_split(spec, today=TODAY)[0]

    def test_a_clean_slide_passes(self):
        spec = base(slide(title="対象は市場の{{dp:share}}にとどまる",
                          figures=[{"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        self.assertEqual(self.blocking(spec), [])

    def test_the_value_must_be_in_its_excerpt(self):
        spec = base(slide(figures=[{"type": "vbars", "evidence": ["a"]}, NOTE]))
        spec["dataPoints"][0]["excerpt"] = "合計 1,300 社"
        self.assertTrue(any("1,200" in m for m in self.blocking(spec)))
        spec["dataPoints"][0]["inExcerpt"] = "1,300"
        self.assertFalse(any("excerpt" in m for m in self.blocking(spec)))

    def test_full_width_digits_count_as_digits(self):
        spec = base(slide(figures=[{"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        spec["dataPoints"][0]["excerpt"] = "合計１，２００社"
        self.assertEqual(self.blocking(spec), [])

    def test_a_calc_that_does_not_recompute_fails(self):
        spec = base(slide(title="対象は{{dp:share}}", figures=[
            {"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        spec["dataPoints"][2]["value"] = 30
        self.assertTrue(any("calc" in m for m in self.blocking(spec)))

    def test_rounding_to_the_shown_decimals_is_fine(self):
        points = [{"id": "a", "value": 3, "sourceId": "s1", "excerpt": "3",
                   "locator": "x"},
                  {"id": "r", "value": 33.3, "calc": "1/{a}*100"}]
        spec = base(slide(title="{{dp:r}}が該当する", figures=[
            {"type": "vbars", "evidence": ["a"]}, NOTE]), points=points)
        self.assertEqual(self.blocking(spec), [])

    def test_a_chart_lists_its_evidence(self):
        spec = base(slide(figures=[{"type": "vbars"}, NOTE]))
        self.assertTrue(any("evidence" in m for m in self.blocking(spec)))

    def test_sourced_numbers_need_a_source_note(self):
        spec = base(slide(figures=[{"type": "vbars", "evidence": ["a", "b"]}]))
        self.assertTrue(any("source_note" in m for m in self.blocking(spec)))

    def test_a_bare_number_in_a_title_blocks_and_in_a_body_advises(self):
        spec = base(slide(title="売上は120億円に伸びる", body=["前年は98億円"],
                          figures=[{"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        blocking, advice = ev.audit_split(spec, today=TODAY)
        self.assertTrue(any("'120'" in m for m in blocking))
        self.assertTrue(any("'98'" in m for m in advice))

    def test_years_dates_ordinals_counts_and_plain_numbers_are_not_data(self):
        for text in ("2026年に始める", "4月10日に決める", "第3四半期に入る",
                     "3つの施策で進める", "Step 2 で止める", "FY27 の計画",
                     "ScalarDB 3.12 を使う"):
            with self.subTest(text=text):
                self.assertEqual(ev.bare_numbers(text, {"3.12"}), [])

    def test_estimates_need_assumptions_and_basis(self):
        points = [{"id": "a", "value": 2, "assumption": True, "basis": "仮置き"},
                  {"id": "e", "value": 4, "calc": "{a}*2", "estimate": True}]
        spec = base(slide(title="{{dp:e}}倍になる"), points=points)
        found = " ".join(self.blocking(spec))
        self.assertIn("assumptions", found)
        self.assertIn("basis", found)

    def test_an_estimate_on_three_inputs_needs_ranges(self):
        points = [{"id": x, "value": 2, "assumption": True, "basis": "仮"}
                  for x in "xyz"]
        points.append({"id": "e", "value": 8, "calc": "{x}*{y}*{z}",
                       "estimate": True, "assumptions": ["独立"], "basis": "x×y×z"})
        spec = base(slide(title="{{dp:e}}倍になる", figures=[NOTE]), points=points)
        self.assertTrue(any("'range'" in m for m in self.blocking(spec)))
        for p in points[:3]:
            p["range"] = [1, 3]
        self.assertFalse(any("'range'" in m for m in self.blocking(spec)))

    def test_without_an_auto_note_the_basis_must_be_on_the_slide(self):
        points = [{"id": "a", "value": 2, "assumption": True, "basis": "近隣店の実績"}]
        spec = base(slide(title="{{dp:a}}件になる"), points=points)
        self.assertTrue(any("basis" in m for m in self.blocking(spec)))
        spec["slides"][0]["body"] = ["近隣店の実績から置いた"]
        self.assertEqual(self.blocking(spec), [])

    def test_sources_are_tiered_and_dated(self):
        srcs = [{"id": "s1", "title": "ブログ", "url": "https://x", "tier": "T4"}]
        spec = base(slide(figures=[{"type": "vbars", "evidence": ["a"]}, NOTE]),
                    srcs=srcs, points=[{"id": "a", "value": 1, "sourceId": "s1",
                                        "excerpt": "1", "locator": "x"}])
        found = " ".join(self.blocking(spec))
        self.assertIn("T4", found)
        self.assertIn("accessed", found)
        srcs[0].update(tier="T1", accessed="2026-12-01", published="2019")
        blocking, advice = ev.audit_split(spec, today=TODAY)
        self.assertEqual(blocking, [])
        self.assertTrue(any("stillValid" in m for m in advice))

    def test_placeholders_need_a_sticker_and_block_a_full_deck(self):
        points = [{"id": "q", "placeholder": True, "label": "競合の宅配比率",
                   "where": "業界団体の調査"}]
        sl = slide(title="競合の宅配比率は{{dp:q}}")
        ghost = base(sl, points=points, storyline={"mode": "ghost"})
        self.assertTrue(any("data_needed" in m for m in self.blocking(ghost)))
        sl["figures"] = [{"type": "data_needed", "x": 7, "y": 0.2}]
        self.assertEqual(self.blocking(ghost), [])
        full = base(sl, points=points, storyline={"mode": "full"})
        self.assertTrue(any("no source" in m for m in self.blocking(full)))

    def test_a_failed_recheck_is_advice_and_a_footnote(self):
        spec = base(slide(title="対象は{{dp:share}}", figures=[
            {"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        spec["dataPoints"][0]["verified"] = {"status": "not_found", "at": "2026-12-09"}
        blocking, advice = ev.audit_split(spec, today=TODAY)
        self.assertEqual(blocking, [])
        self.assertTrue(any("re-check" in m for m in advice))
        out = ev.substitute(spec)
        note = out["slides"][0]["figures"][1]
        self.assertTrue(any("A" in n and "再確認" in n for n in note["notes"]))
        self.assertEqual(ev.grade("a", spec), "C")
        self.assertEqual(ev.grade("share", spec), "C")


class ClaimTest(unittest.TestCase):
    def spec(self, cite):
        sp = base(slide(figures=[
            {"type": "table", "x": 0.5, "y": 1.2, "w": 9, "headers": ["社", "発表"],
             "rows": [["A社", "有償で提供"]]},
            dict(NOTE, cite=cite)]),
            points=[], srcs=[
                {"id": "pr", "title": "発表", "publisher": "A社",
                 "url": "https://example.org/pr", "accessed": "2026-12-01",
                 "published": "2026-08", "tier": "T2"}])
        sp["claims"] = [{"id": "paid", "sourceId": "pr",
                         "excerpt": "有償提供を開始", "locator": "本文"}]
        return sp

    def test_a_cited_claim_puts_its_source_in_the_auto_note(self):
        sp = self.spec(["paid"])
        self.assertEqual(ev.check_spec(sp), [])
        note = ev.substitute(sp)["slides"][0]["figures"][1]
        self.assertIn("A社", note["source"])
        self.assertEqual(ev.audit_split(sp, today=TODAY)[1], [])

    def test_an_uncited_source_and_claim_are_reported(self):
        # The slide shows the statement, but nothing ties it to the release
        sp = self.spec([])
        advice = ev.audit_split(sp, today=TODAY)[1]
        self.assertTrue(any("sources (pr)" in m for m in advice), advice)
        self.assertTrue(any("claims (paid)" in m for m in advice), advice)

    def test_a_cite_of_an_unknown_claim_stops_the_build(self):
        problems = ev.check_spec(self.spec(["nope"]))
        self.assertTrue(any("nope" in m for m in problems), problems)


class DensityTest(unittest.TestCase):
    def test_a_long_citation_does_not_count_as_prose(self):
        import visual_density as vd
        page = slide(figures=[{"type": "source_note", "x": 0.5, "y": 4.8, "w": 9,
                               "source": "長い出典" * 100}])
        self.assertLess(vd.page_width(page), 40)


class SubstituteTest(unittest.TestCase):
    def test_tokens_print_and_notes_compose(self):
        spec = base(slide(title="対象は市場の{{dp:share}}", figures=[
            {"type": "vbars", "evidence": ["a", "b"]}, NOTE]))
        out = ev.substitute(spec)
        self.assertEqual(out["slides"][0]["title"], "対象は市場の25%")
        self.assertEqual(out["slides"][0]["figures"][1]["source"],
                         "架空統計局「統計」（2026）")
        self.assertIn("{{dp:share}}", spec["slides"][0]["title"])  # not mutated

    def test_an_english_deck_cites_in_english(self):
        spec = base(slide(title="{{dp:share}} of the market", figures=[
            {"type": "vbars", "evidence": ["a", "b"]}, NOTE]), lang="en")
        out = ev.substitute(spec)
        self.assertEqual(out["slides"][0]["figures"][1]["source"],
                         "架空統計局, 統計 (2026)")

    def test_a_placeholder_prints_a_question_mark(self):
        spec = base(slide(title="{{dp:q}}"), points=[
            {"id": "q", "placeholder": True, "label": "x"}])
        self.assertEqual(ev.substitute(spec)["slides"][0]["title"], "?")


class StorylineTest(unittest.TestCase):
    def story(self, **over):
        st = {"governingThought": "まず小さく試して判断する",
              "sections": [{"message": "需要がある", "slides": ["s1"]},
                           {"message": "採算が合う", "slides": ["s2"]},
                           {"message": "撤退線を決めておく", "slides": ["s3"]}]}
        st.update(over)
        return st

    def spec(self, slides=None, **over):
        slides = slides or [
            {"layout": "COVER", "title": "表紙"},
            slide(id="s1", title="来店客の多くがネット注文を望んでいる"),
            slide(id="s2", title="初期費用は1年余りで回収できる見込みだ"),
            slide(id="s3", title="注文数の下限で撤退を決めておけば損失は限られる"),
        ]
        return {"title": "t", "slides": slides, "storyline": self.story(**over)}

    def test_a_sound_storyline_passes(self):
        self.assertEqual(sa.audit_split(self.spec()), ([], []))

    def test_a_slide_under_no_section_and_out_of_order(self):
        spec = self.spec()
        spec["storyline"]["sections"][0]["slides"] = ["s3"]
        spec["storyline"]["sections"][2]["slides"] = ["s1"]
        found = " ".join(sa.audit_split(spec)[0])
        self.assertIn("out of order", found)
        spec["storyline"]["sections"][2]["slides"] = []
        self.assertIn("under no section", " ".join(sa.audit_split(spec)[0]))

    def test_section_count_and_governing_thought(self):
        spec = self.spec(governingThought="", sections=[
            {"message": "需要がある", "slides": ["s1", "s2", "s3"]}])
        found = " ".join(sa.audit_split(spec)[0])
        self.assertIn("governingThought", found)
        self.assertIn("1 sections", found)

    def test_titles_are_judgments(self):
        spec = self.spec()
        spec["slides"][1]["title"] = "市場規模について"
        spec["slides"][2]["title"] = "回収できる。"
        spec["slides"][3]["title"] = "あ" * 41
        found = " ".join(sa.audit_split(spec)[0])
        for word in ("label", "period", "41"):
            self.assertIn(word, found)

    def test_a_count_word_matches_a_list(self):
        spec = self.spec()
        spec["slides"][3]["title"] = "撤退は3つの基準で決める"
        spec["slides"][3]["figures"] = [{"type": "cards", "items": [["a", "b"], ["c", "d"]]}]
        self.assertTrue(any("counts 3" in m for m in sa.audit_split(spec)[0]))
        spec["slides"][3]["figures"][0]["items"].append(["e", "f"])
        self.assertEqual(sa.audit_split(spec)[0], [])
        self.assertEqual(sa._count_words("Three levers close the gap"),
                         [(3, "Three levers")])

    def test_a_title_number_is_shown_or_built_on_the_slide(self):
        spec = base({"layout": "COVER", "title": "表紙"},
                    slide(id="s1", title="対象は{{dp:share}}にとどまる",
                          figures=[NOTE]),
                    slide(id="s2", title="来店客の多くが注文を望んでいる"),
                    slide(id="s3", title="撤退線を決めれば損失は限られる"),
                    storyline={"governingThought": "試す",
                               "frame": [], "sections": [
                                   {"message": "a", "slides": ["s1"]},
                                   {"message": "b", "slides": ["s2"]},
                                   {"message": "c", "slides": ["s3"]}]})
        self.assertTrue(any("title's number" in m for m in sa.audit_split(spec)[0]))
        spec["slides"][1]["figures"].insert(0, {"type": "vbars", "evidence": ["a", "b"]})
        self.assertFalse(any("title's number" in m for m in sa.audit_split(spec)[0]))

    def test_so_what_is_rationed(self):
        sw = {"type": "so_what", "text": "x"}
        slides = [{"layout": "COVER", "title": "表紙"}] + [
            slide(id=f"s{i}", title=f"判断その{i}は成り立つと言える",
                  figures=[sw]) for i in range(1, 4)]
        spec = self.spec(slides=slides)
        advice = sa.audit_split(spec)[1]
        self.assertTrue(any("in a row" in m for m in advice))
        self.assertTrue(any("so_what closes" in m for m in advice))


class DecisionAuditTest(unittest.TestCase):
    def test_the_demo_audit_is_complete(self):
        self.assertEqual(sa.audit_split(demo())[0], [])

    def test_required_parts_gates_and_triage(self):
        spec = demo()
        da = spec["decisionAudit"]
        del da["alternative"]
        da["gates"] = da["gates"][:1]
        da["gates"][0].pop("when")
        da["findings"].append({"text": "x", "triage": "body"})
        da["findings"].append({"text": "y", "triage": "drop"})
        da["cases"]["holdsInStress"] = False
        found = " ".join(sa.audit_split(spec)[0])
        for word in ("alternative", "1 gates", "'when'", "names the slide",
                     "says why", "closeTheGap"):
            self.assertIn(word, found)

    def test_required_by_the_storyline(self):
        spec = demo()
        del spec["decisionAudit"]
        self.assertTrue(any("requireDecisionAudit" in m
                            for m in sa.audit_split(spec)[0]))

    def test_a_gate_in_the_appendix_is_not_on_the_main_deck(self):
        spec = demo()
        spec["storyline"]["appendix"] = ["s-gates"]
        spec["storyline"]["sections"][2]["slides"] = ["s-economics"]
        spec["storyline"]["sections"][1]["slides"] = []
        self.assertTrue(any("main-deck" in m for m in sa.audit_split(spec)[0]))


class OutlineLedgerTest(unittest.TestCase):
    def ledger(self) -> dict:
        spec = demo()
        spec["outline"] = True
        spec["slides"] = [
            {"title": "表紙"},
            {"id": "s-summary", "title": "まず{{dp:pilot_stores}}で試して決める"},
            {"id": "s-demand", "title": "来店客の{{dp:share_online}}が注文を望む",
             "shows": ["want_online", "survey_n"]},
            {"id": "s-economics", "title": "年{{dp:revenue}}を上積みできる",
             "shows": ["orders", "ticket", "days", "margin", "setup", "payback"]},
            {"id": "s-gates", "title": "広げるか止めるかは2つの基準で決める",
             "shows": ["gate_orders"]},
        ]
        return spec

    def test_a_code_built_deck_is_audited_from_its_ledger(self):
        spec = self.ledger()
        self.assertEqual(ev.check_spec(spec) + sa.check_spec(spec), [])
        self.assertEqual(ev.audit_split(spec, today=TODAY)[0], [])
        self.assertEqual(sa.audit_split(spec)[0], [])

    def test_the_ledger_still_catches_title_numbers_and_shows(self):
        spec = self.ledger()
        spec["slides"][2]["title"] = "来店客の34%が注文を望む"
        spec["slides"][3]["shows"].append("nope")
        self.assertTrue(any("nope" in m for m in ev.check_spec(spec)))
        spec["slides"][3]["shows"].pop()
        self.assertTrue(any("'34'" in m for m in ev.audit_split(spec, today=TODAY)[0]))

    def test_the_ledger_builds_a_workbook(self):
        with tempfile.TemporaryDirectory() as d:
            info = build_sources.build_xlsx(self.ledger(), str(Path(d) / "x.xlsx"))
        self.assertEqual(info["pages"], 4)


class WorkbookTest(unittest.TestCase):
    def test_the_demo_workbook_has_live_formulas(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "demo-sources.xlsx"
            info = build_sources.build_xlsx(demo(), str(path))
            wb = load_workbook(path)
        self.assertEqual(info["points"], 12)
        for name in ("Index", "p3", "p4", "Calculations", "Sensitivity", "Sources"):
            self.assertIn(name, wb.sheetnames)
        calc = {r[0]: r for r in wb["Calculations"].iter_rows(values_only=True)}
        self.assertEqual(calc["revenue"][3], "='p4'!$C$4*'p4'!$C$5*'p4'!$C$6")
        self.assertTrue(str(calc["payback"][3]).startswith("='p4'!$C$8/"))
        p4 = {r[0]: r for r in wb["p4"].iter_rows(values_only=True)}
        self.assertEqual(p4["revenue"][2], "='Calculations'!$D$3")
        self.assertEqual(p4["ticket"][5], "B")
        sens = list(wb["Sensitivity"].iter_rows(values_only=True))
        self.assertEqual(len(sens), 1 + 3 + 5)
        self.assertEqual(sens[1][7], "=E2-'Calculations'!$D$3")
        charts = wb["Sensitivity"]._charts
        self.assertEqual(len(charts), 2)              # one tornado per estimate
        self.assertTrue(all(s.invertIfNegative is False
                            for c in charts for s in c.series))

    def test_expand_inlines_intermediate_calcs(self):
        points = ev.data_points(demo())
        self.assertEqual(build_sources.expand("payback", points),
                         "{setup}/(({orders}*{ticket}*{days})*{margin})*12")


class VerifyTest(unittest.TestCase):
    def test_found_not_found_and_unreachable(self):
        spec = base(points=[
            {"id": "a", "value": 1200, "sourceId": "s1",
             "excerpt": "合計 1,200 社", "locator": "表 1"},
            {"id": "b", "value": 300, "sourceId": "s1",
             "excerpt": "うち 300 社", "locator": "表 1"},
            {"id": "c", "value": 5, "sourceId": "s2", "excerpt": "5", "locator": "x"}],
            srcs=[{"id": "s1", "url": "https://example.org/a", "accessed": "2026-12-01"},
                  {"id": "s2", "url": "https://example.org/down", "accessed": "2026-12-01"}])

        def fake(url):
            if url.endswith("down"):
                raise OSError("offline")
            return ("<html><script>x</script><p>合計１，２００ 社</p></html>"
                    .encode("utf-8"), "text/html; charset=utf-8")
        got = {i: s for i, _u, s in vs.verify(spec, fetcher=fake, today=TODAY)}
        self.assertEqual(got, {"a": "found", "b": "not_found", "c": "unreachable"})
        self.assertEqual(spec["dataPoints"][0]["verified"],
                         {"status": "found", "at": "2026-12-10", "by": "script"})

    def test_claims_are_rechecked_too(self):
        spec = base(points=[], srcs=[
            {"id": "pr", "url": "https://example.org/pr", "accessed": "2026-12-01"}])
        spec["claims"] = [
            {"id": "paid", "sourceId": "pr", "excerpt": "9月15日より有償提供を開始"},
            {"id": "gone", "sourceId": "pr", "excerpt": "無料で提供"}]
        page = "<p>9月15日より有償提供を開始します</p>".encode("utf-8")
        got = {i: s for i, _u, s in vs.verify(
            spec, fetcher=lambda u: (page, "text/html"), today=TODAY)}
        self.assertEqual(got, {"paid": "found", "gone": "not_found"})

    def test_a_workbook_row_can_be_quoted(self):
        import io
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active.append(["図1", None, "（％）"])
        wb.active.append(["従業員49 人以下(n=1,809)", 26.5, 45.6, 12.0])
        buf = io.BytesIO()
        wb.save(buf)
        text = vs.page_text(buf.getvalue(), "application/octet-stream",
                            "https://example.org/data.xlsx")
        self.assertTrue(vs.contains(text, "従業員49人以下(n=1,809) 26.5 45.6 12"))

    def test_file_sources_are_not_fetched(self):
        def boom(url):
            raise AssertionError(url)
        self.assertEqual(vs.verify(demo(), fetcher=boom), [])


class BuildDeckTest(unittest.TestCase):
    def run_dry(self, spec: dict) -> subprocess.CompletedProcess:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False)
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_deck.py"), "--spec",
             f.name, "--dry-run", "--strict"], capture_output=True, text=True,
            cwd=ROOT)

    def test_the_demo_passes_strict(self):
        r = self.run_dry(demo())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("evidence and storyline audit: no problems", r.stdout)

    def test_the_research_examples_pass_strict(self):
        # Real public data plus a fictional company, claims cited
        for name in ("evidence-research-demo.json",
                     "evidence-manufacturing-demo.json"):
            with self.subTest(name):
                spec = json.loads((ROOT / "examples" / name)
                                  .read_text(encoding="utf-8"))
                r = self.run_dry(spec)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("evidence and storyline audit: no problems",
                              r.stdout)

    def test_the_demo_as_a_ghost_deck_prints_question_marks(self):
        spec = copy.deepcopy(demo())
        spec["storyline"]["mode"] = "ghost"
        orders = next(d for d in spec["dataPoints"] if d["id"] == "orders")
        orders.clear()
        orders.update(id="orders", placeholder=True, label="1日の注文数",
                      where="試行店の注文ログ")
        econ = spec["slides"][3]
        self.assertTrue(any("data_needed" in m for m in ev.audit_split(spec)[0]))
        econ["figures"].append({"type": "data_needed", "x": 7.3, "y": 0.15})
        self.assertEqual(ev.audit_split(spec)[0], [])
        self.assertEqual(ev.substitute(spec)["slides"][3]["title"],
                         "年?を上積みでき、初期費用は?で回収できる")
        self.assertEqual(ev.grade("payback", spec), "?")
        r = self.run_dry(spec)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        spec["storyline"]["mode"] = "full"
        self.assertEqual(self.run_dry(spec).returncode, 1)

    def test_a_chart_still_printing_a_holes_number_is_caught(self):
        spec = copy.deepcopy(demo())
        spec["storyline"]["mode"] = "ghost"
        want = next(d for d in spec["dataPoints"] if d["id"] == "want_online")
        want.clear()
        want.update(id="want_online", placeholder=True, label="使いたい人数",
                    where="来店客アンケート")
        demand = spec["slides"][2]
        demand["figures"].append({"type": "data_needed", "x": 7.3, "y": 0.15})
        blocking = ev.audit_split(spec)[0]
        self.assertTrue(any("hbars" in m and "want_online" in m
                            for m in blocking), blocking)
        bars = next(f for f in demand["figures"] if f["type"] == "hbars")
        bars["items"][1][2] = "?人"
        self.assertEqual(ev.audit_split(spec)[0], [])
        note = next(f for f in ev.substitute(spec)["slides"][2]["figures"]
                    if f["type"] == "source_note")
        self.assertIn("※未確定（使いたい人数）：来店客アンケート", note["notes"])

    def test_a_page_of_proposals_only_gets_notes_without_a_source_line(self):
        # Proposed values have a basis but no document: the note used to
        # print "出典: —" under their bases
        spec = base(slide(title="判断の基準は{{dp:g}}", figures=[
            {"type": "lead_in", "x": 0.5, "y": 1.2, "w": 9, "text": "{{dp:g}}で見直す"},
            dict(NOTE)]),
            points=[{"id": "g", "label": "基準", "value": 16, "suffix": "%",
                     "choice": True, "basis": "改善が2ポイント未満なら届かない"}])
        note = next(f for f in ev.substitute(spec)["slides"][0]["figures"]
                    if f["type"] == "source_note")
        self.assertEqual(note["source"], "")
        self.assertTrue(note["notes"])
        import build_deck as bd
        from diagrams import Canvas
        c = Canvas(bd._StubDeck(), "slide", {})
        c.source_note(0.5, 4.8, 9, note["source"], notes=note["notes"],
                      grow_up=True)
        text = [r["insertText"]["text"] for r in c.deck.requests if "insertText" in r]
        self.assertFalse(any("出典" in t for t in text), text)
        with self.assertRaises(ValueError):
            c.source_note(0.5, 4.8, 9, "", notes=[])

    def test_a_broken_number_fails_strict(self):
        spec = copy.deepcopy(demo())
        spec["dataPoints"][3]["value"] = 40.0   # share_online: 412/1200 ≠ 40
        r = self.run_dry(spec)
        self.assertEqual(r.returncode, 1)
        self.assertIn("share_online", r.stderr)


if __name__ == "__main__":
    unittest.main()
