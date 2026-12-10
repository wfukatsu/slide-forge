#!/usr/bin/env python3
"""Build the source workbook for an evidence deck spec.

    .venv/bin/python scripts/build_sources.py --spec deck.json --dry-run   # check only (offline)
    .venv/bin/python scripts/build_sources.py --spec deck.json             # out/sources/<title>-sources.xlsx
    .venv/bin/python scripts/build_sources.py --spec deck.json --out path.xlsx
    .venv/bin/python scripts/build_sources.py --spec deck.json --gsheet [--folder <Drive folder>]

Every number a deck shows, traced in one workbook a reviewer can check
without opening the deck (``references/evidence.md``):

- **Index** — every page, its title, and how many of its numbers are
  sourced, weak, estimated, proposed or still missing; the grade legend.
- **p3, p4, …** — one sheet per page that shows numbers: value, unit,
  grade, source, tier, URL or file, the verbatim excerpt, where in the
  source, when it was accessed, the last re-check. A number shown on an
  earlier page is a live reference to that page's cell.
- **Calculations** — every calculated number as a live Excel formula over
  the cells it comes from, with its assumptions and basis; inputs no page
  shows sit here too.
- **Sensitivity** — for an estimate on three or more inputs with ranges,
  the result with each input at its low and its high and its change from
  the base (live formulas), with a tornado chart per estimate.
- **Sources** — every source with publisher, tier, URL or file and dates.
- **Data needed** — every placeholder, what data it needs and where to look.

The spec is the source of truth: re-run after changing it. ``--gsheet``
converts the same xlsx into a Google Spreadsheet (build_sheet.upload_gsheet).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
import evidence  # noqa: E402
import storyline_audit  # noqa: E402

HEADER_FILL = "1F3864"
NOTE_COLOR = "808080"
GRADE_FILL = {"A": "E2EFDA", "B": "FFFFFF", "C": "FCE4D6", "D": "DDEBF7",
              "E": "FFF2CC", "?": "F8CBAD"}

register({
    "Build the source workbook (every number, its source and calculation) "
    "for an evidence deck spec":
        "出典つきデッキ spec の出典ワークブック（数字ごとの出典と計算）を作る",
    "path to the deck spec JSON": "デッキ spec JSON のパス",
    "xlsx output path (default: out/sources/<title>-sources.xlsx)":
        "xlsx の出力先（既定: out/sources/<タイトル>-sources.xlsx）",
    "check only (no file, no API calls)": "検査のみ（ファイルも API も使わない）",
    "also create a Google Spreadsheet (converted upload of the xlsx)":
        "Google スプレッドシートも作る（xlsx を変換アップロード）",
    "Drive folder URL or ID for the Google Spreadsheet":
        "Google スプレッドシートを置く Drive フォルダの URL か ID",
    "The spec has no 'dataPoints'; there is nothing to trace":
        "spec に 'dataPoints' がないので、追跡する数字がありません",
    "The spec has problems:": "spec に問題があります:",
    "OK: {n} data point(s) on {pages} page(s), {sources} source(s); grades "
    "{grades}":
        "OK: {pages} ページに {n} 個のデータポイント、出典 {sources} 件。"
        "評価 {grades}",
    "  {n} finding(s) from the evidence audit; run build_deck.py --dry-run "
    "--strict to see them":
        "  出典の検査に {n} 件の指摘があります。build_deck.py --dry-run "
        "--strict で確認してください",
})

HEAD = {
    "ja": {
        "index": ["ページ", "スライド id", "タイトル", "数字", "出典あり(A/B)",
                  "弱い(C)", "推計(E)", "提案値(D)", "未取得(?)"],
        "page": ["ID", "項目", "値", "単位", "表示", "評価", "種類", "出典",
                 "tier", "URL / ファイル", "原文の引用", "出典内の位置",
                 "参照日", "再確認", "ほかの使用ページ"],
        "calc": ["ID", "項目", "式", "値（計算）", "spec の値", "推計", "前提",
                 "根拠", "下限", "上限"],
        "sens": ["推計", "入力", "入力の下限", "入力の上限", "結果（下限）",
                 "結果（上限）", "振れ幅", "下限でのベースとの差",
                 "上限でのベースとの差"],
        "src": ["ID", "タイトル", "発行者", "tier", "URL", "ファイル", "公開",
                "参照日", "今も成り立つ理由", "使っている数字"],
        "need": ["ID", "必要なデータ", "探す先", "ページ"],
        "sheets": {"index": "Index", "calc": "Calculations",
                   "sens": "Sensitivity", "src": "Sources",
                   "need": "Data needed"},
        "legend": "評価",
        "grades": {"A": "出典あり・再確認で原文を確認済み",
                   "B": "出典あり・未再確認",
                   "C": "弱い：孫引き（T3）か、再確認で見つからず",
                   "D": "提案値：デッキが提案する値（試行規模・閾値）",
                   "E": "推計：書かれた前提に基づく",
                   "?": "未取得：データがまだ必要"},
        "unshown": "（どのページにも出ない入力）",
    },
    "en": {
        "index": ["Page", "Slide id", "Title", "Numbers", "Sourced (A/B)",
                  "Weak (C)", "Estimates (E)", "Proposed (D)", "Missing (?)"],
        "page": ["ID", "Label", "Value", "Unit", "Display", "Grade", "Kind",
                 "Source", "Tier", "URL / file", "Excerpt", "Locator",
                 "Accessed", "Re-check", "Also on pages"],
        "calc": ["ID", "Label", "Formula", "Value (live)", "Spec value",
                 "Estimate", "Assumptions", "Basis", "Low", "High"],
        "sens": ["Estimate", "Input", "Input low", "Input high",
                 "Result at low", "Result at high", "Swing",
                 "Change from base at low", "Change from base at high"],
        "src": ["ID", "Title", "Publisher", "Tier", "URL", "File",
                "Published", "Accessed", "Still valid because",
                "Used by"],
        "need": ["ID", "Data needed", "Where to look", "Pages"],
        "sheets": {"index": "Index", "calc": "Calculations",
                   "sens": "Sensitivity", "src": "Sources",
                   "need": "Data needed"},
        "legend": "Grade",
        "grades": evidence.GRADES,
        "unshown": "(an input no page shows)",
    },
}


def _q(sheet: str) -> str:
    return "'" + sheet.replace("'", "''") + "'"


def expand(dp_id: str, points: dict[str, dict]) -> str:
    """A calculation written over its leaf inputs only, as {id} references."""
    dp = points[dp_id]
    if dp.get("calc") is None:
        return "{" + dp_id + "}"

    def sub(m):
        ref = m.group(1)
        if (points.get(ref) or {}).get("calc") is None:
            return m.group(0)
        return "(" + expand(ref, points) + ")"
    return evidence.CALC_REF_RE.sub(sub, str(dp["calc"]))


def plan(spec: dict) -> dict:
    """Where each data point lives in the workbook, before writing it."""
    points = evidence.data_points(spec)
    used = evidence.usage(spec)
    pages = sorted({p for ps in used.values() for p in ps})
    per_page: dict[int, list[str]] = {}
    for page in pages:
        ids = [x for x in evidence.slide_points(spec["slides"][page - 1])
               if x in points]
        per_page[page] = ids
    calc_rows: list[str] = [x for x in points
                            if evidence.kind(points[x]) == "derived"]
    unshown = [x for x in points if x not in used
               and evidence.kind(points[x]) != "derived"]
    return {"points": points, "used": used, "pages": pages,
            "per_page": per_page, "calc_rows": calc_rows,
            "unshown": unshown}


def build_xlsx(spec: dict, path: str) -> dict:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    lang = "en" if str(spec.get("lang", "ja")).startswith("en") else "ja"
    H = HEAD[lang]
    shown_spec = evidence.substitute(spec)
    srcs = evidence.sources(spec)
    p = plan(spec)
    points = p["points"]
    wb = Workbook()

    def header(ws, cols, row=1):
        for c, name in enumerate(cols, 1):
            cell = ws.cell(row, c, name)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=HEADER_FILL)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.freeze_panes = f"A{row + 1}"

    def widths(ws, values):
        for c, w in enumerate(values, 1):
            ws.column_dimensions[get_column_letter(c)].width = w

    # Value cells first: a page sheet holds the points it is the first to
    # show; Calculations holds every derived point and every unshown input.
    VALUE_COL = 3
    calc_name = H["sheets"]["calc"]
    home: dict[str, str] = {}
    for page in p["pages"]:
        for r, x in enumerate(p["per_page"][page], 2):
            if x not in home and evidence.kind(points[x]) != "derived":
                home[x] = f"{_q(f'p{page}')}!${get_column_letter(VALUE_COL)}${r}"
    crow = 2
    calc_layout: list[tuple[str, int, bool]] = []
    for x in p["calc_rows"]:
        home[x] = f"{_q(calc_name)}!$D${crow}"
        calc_layout.append((x, crow, False))
        crow += 1
    if p["unshown"]:
        crow += 1                            # a blank row, then the inputs
        for x in p["unshown"]:
            home[x] = f"{_q(calc_name)}!$D${crow}"
            calc_layout.append((x, crow, True))
            crow += 1

    # Index
    ws = wb.active
    ws.title = H["sheets"]["index"]
    header(ws, H["index"])
    counts: dict[str, int] = {}
    for i, s in enumerate(shown_spec["slides"]):
        ids = [x for x in evidence.slide_points(spec["slides"][i]) if x in points]
        g = [evidence.grade(x, spec) for x in ids]
        for x in g:
            counts[x] = counts.get(x, 0) + 1
        ws.append([i + 1, s.get("id") or "", storyline_audit.title_of(s),
                   len(ids), g.count("A") + g.count("B"), g.count("C"),
                   g.count("E"), g.count("D"), g.count("?")])
    r = ws.max_row + 2
    ws.cell(r, 1, H["legend"]).font = Font(bold=True)
    for k, (grade, text) in enumerate(H["grades"].items(), 1):
        ws.cell(r + k, 1, grade).fill = PatternFill(
            "solid", fgColor=GRADE_FILL[grade])
        ws.cell(r + k, 2, text)
    widths(ws, [7, 14, 60, 8, 12, 10, 12, 12, 10])

    # One sheet per page
    for page in p["pages"]:
        ws = wb.create_sheet(f"p{page}")
        header(ws, H["page"])
        for r, x in enumerate(p["per_page"][page], 2):
            d = points[x]
            k = evidence.kind(d)
            src = srcs.get(d.get("sourceId")) or {}
            here = f"{_q(f'p{page}')}!${get_column_letter(VALUE_COL)}${r}"
            if evidence.is_hole(x, points):
                value = "?"
            elif home.get(x) and home[x] != here:
                value = "=" + home[x]
            else:
                value = d.get("value")
            ver = d.get("verified") or {}
            others = [str(n) for n in p["used"].get(x, []) if n != page]
            gr = evidence.grade(x, spec)
            row = [x, d.get("label") or "", value, d.get("unit") or "",
                   evidence.display(d), gr, k,
                   src.get("title") or ("; ".join(
                       srcs[s].get("title", s) for s in
                       evidence._sources_behind(x, points) if s in srcs)),
                   src.get("tier") or "", src.get("url") or src.get("file") or "",
                   d.get("excerpt") or d.get("basis") or d.get("label") or "",
                   d.get("locator") or "",
                   d.get("accessed") or src.get("accessed") or "",
                   (f"{ver.get('status')} {ver.get('at', '')}".strip()
                    if ver else ""), ", ".join(others)]
            ws.append(row)
            ws.cell(r, 6).fill = PatternFill("solid", fgColor=GRADE_FILL[gr])
            ws.cell(r, 11).alignment = Alignment(wrap_text=True, vertical="top")
        widths(ws, [16, 26, 14, 8, 14, 7, 11, 30, 6, 34, 48, 18, 12, 18, 12])

    # Calculations
    ws = wb.create_sheet(calc_name)
    header(ws, H["calc"])
    for x, r, is_input in calc_layout:
        d = points[x]
        if is_input:
            if r - 1 >= 2 and ws.cell(r - 1, 1).value is None:
                ws.cell(r - 1, 2, H["unshown"]).font = Font(
                    italic=True, color=NOTE_COLOR)
            ws.cell(r, 1, x)
            ws.cell(r, 2, d.get("label") or "")
            ws.cell(r, 4, d.get("value") if evidence.kind(d) != "placeholder"
                    else None)
            ws.cell(r, 8, d.get("basis") or d.get("excerpt") or "")
        else:
            refs = {ref: home[ref] for ref in evidence.calc_refs(str(d["calc"]))
                    if ref in home}
            ws.cell(r, 1, x)
            ws.cell(r, 2, d.get("label") or "")
            ws.cell(r, 3, str(d["calc"]))
            if len(refs) == len(evidence.calc_refs(str(d["calc"]))):
                ws.cell(r, 4, evidence.excel_formula(str(d["calc"]), refs))
            ws.cell(r, 5, d.get("value"))
            ws.cell(r, 6, "✓" if evidence.is_estimate(x, points) else "")
            ws.cell(r, 7, "\n".join(map(str, d.get("assumptions") or [])))
            ws.cell(r, 8, d.get("basis") or d.get("formula") or "")
        rng = d.get("range")
        if isinstance(rng, list) and len(rng) == 2:
            ws.cell(r, 9, rng[0])
            ws.cell(r, 10, rng[1])
    widths(ws, [16, 28, 34, 16, 14, 8, 40, 36, 12, 12])

    # Sensitivity: each leaf at its low and high, the rest at base
    sens_rows = []
    for x in points:
        d = points[x]
        if not (d.get("estimate") and evidence.kind(d) == "derived"):
            continue
        leaves = evidence.leaf_inputs(x, points)
        ranged = [leaf for leaf in leaves
                  if isinstance(points[leaf].get("range"), list)]
        if len(leaves) >= 3 and ranged:
            sens_rows.append((x, leaves, ranged))
    if sens_rows:
        ws = wb.create_sheet(H["sheets"]["sens"])
        header(ws, H["sens"])
        from openpyxl.chart import BarChart, Reference, Series
        from openpyxl.chart.data_source import AxDataSource, StrRef
        r = 2
        chart_row = 2
        for x, leaves, ranged in sens_rows:
            body = expand(x, points)
            first = r
            for leaf in ranged:
                lo_cell = f"$C${r}"
                hi_cell = f"$D${r}"
                rng = points[leaf]["range"]
                ws.cell(r, 1, points[x].get("label") or x)
                ws.cell(r, 2, points[leaf].get("label") or leaf)
                ws.cell(r, 3, rng[0])
                ws.cell(r, 4, rng[1])
                base = {ref: home[ref] for ref in leaves if ref in home}
                if len(base) == len(leaves):
                    ws.cell(r, 5, evidence.excel_formula(
                        body, {**base, leaf: lo_cell}))
                    ws.cell(r, 6, evidence.excel_formula(
                        body, {**base, leaf: hi_cell}))
                    ws.cell(r, 7, f"=ABS(F{r}-E{r})")
                    ws.cell(r, 8, f"=E{r}-{home[x]}")
                    ws.cell(r, 9, f"=F{r}-{home[x]}")
                r += 1
            # A tornado chart per estimate: how far the result moves from
            # its base when each input goes to its low and to its high —
            # bars left and right of zero, one pair per input.
            chart = BarChart()
            chart.type = "bar"
            chart.grouping = "clustered"
            chart.overlap = 100
            chart.gapWidth = 40
            chart.title = str(points[x].get("label") or x)
            cats = Reference(ws, min_col=2, min_row=first, max_row=r - 1)
            for col in (8, 9):
                series = Series(Reference(ws, min_col=col, min_row=first,
                                          max_row=r - 1),
                                title_from_data=False,
                                title=str(ws.cell(1, col).value))
                series.cat = AxDataSource(strRef=StrRef(f=str(cats)))
                # Excel's default paints a negative bar white: the half of
                # the tornado left of zero would vanish
                series.invertIfNegative = False
                chart.series.append(series)
            chart.y_axis.title = None
            chart.x_axis.tickLblPos = "low"
            chart.height = max(4.0, 1.1 * len(ranged) + 2.5)
            chart.width = 16
            ws.add_chart(chart, f"K{chart_row}")
            chart_row += int(chart.height * 2) + 2
        widths(ws, [28, 28, 12, 12, 16, 16, 14, 16, 16])

    # Sources
    ws = wb.create_sheet(H["sheets"]["src"])
    header(ws, H["src"])
    for sid, s in srcs.items():
        users = [x for x, d in points.items() if d.get("sourceId") == sid]
        ws.append([sid, s.get("title") or "", s.get("publisher") or "",
                   s.get("tier") or "", s.get("url") or "", s.get("file") or "",
                   s.get("published") or "", s.get("accessed") or "",
                   s.get("stillValid") or "", ", ".join(users)])
    widths(ws, [14, 40, 24, 6, 40, 30, 12, 12, 30, 30])

    holes = [x for x, d in points.items() if evidence.kind(d) == "placeholder"]
    if holes:
        ws = wb.create_sheet(H["sheets"]["need"])
        header(ws, H["need"])
        for x in holes:
            d = points[x]
            ws.append([x, d.get("label") or "", d.get("where") or "",
                       ", ".join(map(str, p["used"].get(x, [])))])
        widths(ws, [16, 40, 40, 12])

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    wb.save(path)
    return {"pages": len(p["pages"]), "points": len(points),
            "sources": len(srcs), "grades": counts}


def main() -> int:
    ap = argparse.ArgumentParser(
        description=t("Build the source workbook (every number, its source "
                      "and calculation) for an evidence deck spec"))
    ap.add_argument("--spec", required=True,
                    help=t("path to the deck spec JSON"))
    ap.add_argument("--out", help=t("xlsx output path (default: "
                                    "out/sources/<title>-sources.xlsx)"))
    ap.add_argument("--dry-run", action="store_true",
                    help=t("check only (no file, no API calls)"))
    ap.add_argument("--gsheet", action="store_true",
                    help=t("also create a Google Spreadsheet (converted "
                           "upload of the xlsx)"))
    ap.add_argument("--folder",
                    help=t("Drive folder URL or ID for the Google Spreadsheet"))
    args = ap.parse_args()
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    if not evidence.enabled(spec) or not spec.get("dataPoints"):
        print(t("The spec has no 'dataPoints'; there is nothing to trace"),
              file=sys.stderr)
        return 1
    problems = evidence.check_spec(spec) + storyline_audit.check_spec(spec)
    if problems:
        print(t("The spec has problems:"), file=sys.stderr)
        for msg in problems:
            print(f"  - {msg}", file=sys.stderr)
        return 1
    blocking, _advice = evidence.audit_split(spec)
    title = spec.get("title") or "deck"
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", title).strip("_")[:80] or "deck"
    path = args.out or os.path.join("out", "sources", f"{safe}-sources.xlsx")
    if args.dry_run:
        p = plan(spec)
        grades: dict[str, int] = {}
        for x in p["points"]:
            g = evidence.grade(x, spec)
            grades[g] = grades.get(g, 0) + 1
        print(t("OK: {n} data point(s) on {pages} page(s), {sources} "
                "source(s); grades {grades}", n=len(p["points"]),
                pages=len(p["pages"]), sources=len(evidence.sources(spec)),
                grades=dict(sorted(grades.items()))))
    else:
        info = build_xlsx(spec, path)
        print(t("OK: {n} data point(s) on {pages} page(s), {sources} "
                "source(s); grades {grades}", n=info["points"],
                pages=info["pages"], sources=info["sources"],
                grades=dict(sorted(info["grades"].items()))))
        print(f"  XLSX: {path}")
    if blocking:
        print(t("  {n} finding(s) from the evidence audit; run build_deck.py "
                "--dry-run --strict to see them", n=len(blocking)))
    if args.gsheet or args.folder:
        if args.dry_run:
            return 0
        import _auth
        import build_sheet
        _, drive = _auth.services()
        url = build_sheet.upload_gsheet(drive, path, f"{title}-sources",
                                        args.folder)
        print(f"  Google Spreadsheet: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
