#!/usr/bin/env python3
"""Evidence for the numbers a deck shows: sources, data points, placeholders.

A spec opts in by carrying a top-level ``"dataPoints"`` (and usually
``"sources"``) array. From then on every number the deck shows is meant to
be traceable to a source, a calculation over sourced numbers, a stated
assumption, or an honest "?" — never a number from memory.
``references/evidence.md`` is the authoring guide; this module is what can
be checked from the spec alone, so ``build_deck.py --dry-run --strict`` stops
a deck whose numbers drifted away from their sources.

The pieces:

- ``{{dp:ID}}`` in any slide text prints data point ID: its ``display``, or
  its value with thousands separators and ``suffix``; a placeholder prints
  "?". A chart figure lists the data points it plots in ``"evidence"``.
- A ``source_note`` figure with ``"source": "auto"`` is composed from the
  sources behind the slide's data points, with a note for each estimate
  (its basis) and for each number the last re-check could not find.
- Five kinds of data point, exactly one per point:
  sourced (``sourceId`` + verbatim ``excerpt`` + ``locator``), derived
  (``calc`` over other points, e.g. ``"{small}/{large}*100"``), assumption
  (``assumption: true`` + ``basis``: an input the deck estimates), choice
  (``choice: true`` + ``basis``: a value the deck proposes, such as a pilot
  size or a gate threshold) and placeholder (``placeholder: true`` +
  ``label`` saying what data is needed).

``check_spec`` returns structural problems (the build cannot continue);
``audit_split`` returns (blocking, advice) findings; ``substitute`` returns
the spec with tokens and automatic source notes filled in. Nothing here
touches the network: re-opening sources is ``verify_sources.py``.
"""
from __future__ import annotations

import ast
import copy
import datetime as _dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402

DP_TOKEN_RE = re.compile(r"\{\{dp:([A-Za-z0-9_.\-]+)\}\}")
SHEET_TOKEN_RE = re.compile(r"\{\{sheet:[^}]+\}\}")
CALC_REF_RE = re.compile(r"\{([A-Za-z0-9_.\-]+)\}")
ID_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")
TIERS = ("T1", "T2", "T3", "T4")
STALE_YEARS = 4
VERIFY_STATUSES = ("found", "not_found", "unreachable", "unreadable")

# Figures that plot numbers held as numbers, not text: they say which data
# points they show through "evidence", since there is no token to read.
CHART_TYPES = frozenset({
    "vbars", "vbars_grouped", "vbars_stacked", "hbars", "linechart", "pie",
    "pareto", "waterfall", "sheetsChart",
})
# Figures whose text is not a claim: a citation, a picture, code, the
# sticker itself.
NOT_CLAIMS = frozenset({"source_note", "image", "aiImage", "code_block",
                        "data_needed"})
# Keys of a figure that hold styling or references, never shown text.
SKIP_KEYS = frozenset({
    "type", "fill", "color", "stroke", "accent", "kind", "style", "source",
    "prompt", "icon", "icons", "align", "valign", "font", "preset", "status",
    "lang", "fit", "evidence", "id", "link", "url", "chart", "shape", "good",
    "palette", "colors", "tone", "cite",
})

register({
    "{where}: a claim needs 'sourceId' and a verbatim 'excerpt'":
        "{where}: 記述の根拠には 'sourceId' と原文どおりの 'excerpt' が必要です",
    "{where}: cites '{id}', which is not in claims":
        "{where}: '{id}' を引いていますが、claims にありません",
    "{where}: declared but cited by no number or claim on any slide":
        "{where}: 宣言されていますが、どのスライドの数字・記述からも引かれていません",
    "{where}: no slide cites this claim (add its id to a source_note's 'cite')":
        "{where}: どのスライドもこの記述を引いていません（source_note の 'cite' に id を入れて）",
    "'{key}' must be an array": "'{key}' は配列である必要があります",
    "{where}: 'id' is missing or not a plain id (letters, digits, _ . -)":
        "{where}: 'id' がないか、使えない文字を含んでいます（英数字と _ . - のみ）",
    "{where}: id '{id}' is used twice": "{where}: id '{id}' が重複しています",
    "{where}: tier '{tier}' is not one of {tiers}":
        "{where}: tier '{tier}' は {tiers} のいずれかです",
    "{where}: give exactly one of sourceId, calc, assumption: true, "
    "choice: true or placeholder: true (found {found})":
        "{where}: sourceId / calc / assumption: true / choice: true / "
        "placeholder: true のどれか 1 つだけを指定してください（指定: {found}）",
    "{where}: a choice needs a 'basis' saying why this value":
        "{where}: 提案値（choice）には、その値にした理由の 'basis' が必要です",
    "{where}: sourceId '{id}' is not in sources":
        "{where}: sourceId '{id}' が sources にありません",
    "{where}: calc refers to '{id}', which is not a data point":
        "{where}: calc が参照する '{id}' はデータポイントにありません",
    "{where}: calc '{calc}' is not plain arithmetic over {{id}} references "
    "(+ - * / ** and parentheses)":
        "{where}: calc '{calc}' は {{id}} 参照の四則演算（+ - * / ** と括弧）"
        "で書いてください",
    "{where}: calc refers to itself (through {path})":
        "{where}: calc が自分自身を参照しています（経路: {path}）",
    "{where}: a placeholder needs a 'label' saying what data is needed":
        "{where}: プレースホルダには、必要なデータを書いた 'label' が必要です",
    "{where}: 'value' is missing": "{where}: 'value' がありません",
    "{where}: {{{{dp:{id}}}}} is not a data point":
        "{where}: {{{{dp:{id}}}}} はデータポイントにありません",
    "{where}: shows '{id}', which is not a data point":
        "{where}: shows の '{id}' はデータポイントにありません",
    "{where}: evidence '{id}' is not a data point":
        "{where}: evidence の '{id}' はデータポイントにありません",
    "{{dp:…}} tokens are used but the spec has no 'dataPoints'":
        "{{dp:…}} が使われていますが、spec に 'dataPoints' がありません",
    "{where}: 'range' must be [low, high] numbers":
        "{where}: 'range' は [下限, 上限] の数値で書いてください",
    "{where}: verified.status '{status}' is not one of {allowed}":
        "{where}: verified.status '{status}' は {allowed} のいずれかです",
    # audit findings
    "{where}: no verbatim 'excerpt' copied from the source":
        "{where}: 出典から写した原文の 'excerpt' がありません",
    "{where}: no 'locator' (page, table, section) saying where in the "
    "source it is":
        "{where}: 出典のどこにあるか（ページ・表・節）を示す 'locator' が"
        "ありません",
    "{where}: the value {value} does not appear in its excerpt. Quote the "
    "passage that holds it, or give 'inExcerpt' for how the source writes it":
        "{where}: 値 {value} が excerpt の中にありません。値を含む箇所を引用"
        "するか、出典での書き方を 'inExcerpt' に書いてください",
    "{where}: a web source needs 'accessed' (YYYY-MM-DD)":
        "{where}: Web の出典には 'accessed'（YYYY-MM-DD）が必要です",
    "{where}: a T4 source (blog, vendor claim, aggregator) cannot carry a "
    "number. Find the original":
        "{where}: T4 の出典（ブログ・ベンダーの主張・まとめサイト）の数字は"
        "使えません。元の出典を探してください",
    "{where}: a T3 source reports someone else's number; cite the original "
    "if you can open it":
        "{where}: T3 の出典は他者の数字の孫引きです。開けるなら元の出典を"
        "引用してください",
    "{where}: no 'tier' (T1 statistics/regulators/filings … T4 blogs); say "
    "how strong the source is":
        "{where}: 'tier'（T1 統計・規制当局・開示資料 … T4 ブログ）がありま"
        "せん。出典の確からしさを書いてください",
    "{where}: published {published}, {years} years ago. Use the latest "
    "edition, or say in 'stillValid' why it still holds":
        "{where}: 公開が {published}（{years} 年前）です。最新版を使うか、"
        "今も成り立つ理由を 'stillValid' に書いてください",
    "{where}: calc gives {got}, but the value is {value}":
        "{where}: calc を計算すると {got} ですが、value は {value} です",
    "{where}: calc cannot be computed ({error})":
        "{where}: calc を計算できません（{error}）",
    "{where}: an estimate needs 'assumptions' (every assumption it rests on)":
        "{where}: 推計には、前提をすべて書いた 'assumptions' が必要です",
    "{where}: an estimate needs a one-line 'basis' to show on the slide":
        "{where}: 推計には、スライドに載せる 1 行の 'basis' が必要です",
    "{where}: an estimate on {n} inputs needs a 'range' [low, high] on each "
    "input ({missing}), so the workbook can show what moves it":
        "{where}: {n} 個の入力に基づく推計です。何が結果を動かすかをワーク"
        "ブックで示せるよう、各入力に 'range' [下限, 上限] を付けてください"
        "（未設定: {missing}）",
    "{where}: the last re-check did not find the excerpt ({status}, {at}). "
    "Re-quote the passage, correct the value or replace the source":
        "{where}: 前回の再確認で excerpt が見つかりませんでした（{status}、"
        "{at}）。引用し直すか、値を直すか、出典を差し替えてください",
    "{where}: '{id}' is not shown on any slide":
        "{where}: '{id}' はどのスライドにも使われていません",
    "{where}: the slide shows sourced numbers ({ids}) but has no "
    "source_note figure (\"source\": \"auto\" composes it)":
        "{where}: 出典のある数字（{ids}）を載せていますが source_note の図が"
        "ありません（\"source\": \"auto\" で自動作成できます）",
    "{where}: the slide shows the estimate '{id}' but neither an automatic "
    "source note nor the slide text gives its basis ('{basis}')":
        "{where}: 推計 '{id}' を載せていますが、自動の出典注にもスライドの"
        "文にもその根拠（'{basis}'）がありません",
    "{where}: the slide shows '?' for {ids} but has no data_needed sticker":
        "{where}: {ids} を「?」で載せていますが data_needed のシールがあり"
        "ません",
    "{where}: {figure} plots {ids}, which have no value yet, but shows no "
    "'?': the numbers it still prints have no source":
        "{where}: {figure} は値のない {ids} を描いていますが「?」がありません。"
        "残っている数字には出典がありません",
    "{where}: {figure} plots numbers but lists no 'evidence' data points":
        "{where}: {figure} は数値を描いていますが、'evidence' にデータ"
        "ポイントがありません",
    "{where}: the number '{number}' in the title has no data point; write "
    "it as {{{{dp:ID}}}}":
        "{where}: タイトルの数字 '{number}' にデータポイントがありません。"
        "{{{{dp:ID}}}} で書いてください",
    "{where}: the number '{number}' has no data point; write it as "
    "{{{{dp:ID}}}} (or add it to 'plainNumbers' if it is a name, not data)":
        "{where}: 数字 '{number}' にデータポイントがありません。{{{{dp:ID}}}} "
        "で書くか、データではなく名前の一部なら 'plainNumbers' に入れて"
        "ください",
    "{n} number(s) still have no source: {items}":
        "出典のない数字が {n} 個残っています: {items}",
})


# ---------- reading the spec ----------

def enabled(spec: dict) -> bool:
    return isinstance(spec.get("dataPoints"), list) or \
        isinstance(spec.get("sources"), list)


def data_points(spec: dict) -> dict[str, dict]:
    return {d["id"]: d for d in spec.get("dataPoints") or []
            if isinstance(d, dict) and isinstance(d.get("id"), str)}


def claims(spec: dict) -> dict[str, dict]:
    """Cited statements that are not numbers, by id (spec "claims")."""
    return {c["id"]: c for c in spec.get("claims") or []
            if isinstance(c, dict) and isinstance(c.get("id"), str)}


def cited_claims(slide: dict) -> list[str]:
    """Claim ids a slide's source notes cite ("cite")."""
    out: list[str] = []
    for f in slide.get("figures") or []:
        if isinstance(f, dict) and f.get("type") == "source_note":
            out += [c for c in f.get("cite") or [] if isinstance(c, str)]
    return out


def sources(spec: dict) -> dict[str, dict]:
    return {s["id"]: s for s in spec.get("sources") or []
            if isinstance(s, dict) and isinstance(s.get("id"), str)}


def kind(dp: dict) -> str:
    if dp.get("placeholder"):
        return "placeholder"
    if dp.get("calc") is not None:
        return "derived"
    if dp.get("assumption"):
        return "assumption"
    if dp.get("choice"):
        return "choice"
    return "sourced"


def _kinds_given(dp: dict) -> list[str]:
    found = []
    if dp.get("sourceId") is not None:
        found.append("sourceId")
    if dp.get("calc") is not None:
        found.append("calc")
    if dp.get("assumption"):
        found.append("assumption")
    if dp.get("choice"):
        found.append("choice")
    if dp.get("placeholder"):
        found.append("placeholder")
    return found


def slide_ref(slide: dict, index: int) -> str:
    """How findings name a slide: its id when it has one, else its page."""
    page = index + 1
    return f"p{page}" + (f" ({slide['id']})" if slide.get("id") else "")


def _walk(node, fn, key=None):
    if isinstance(node, str):
        fn(node, key)
    elif isinstance(node, list):
        for v in node:
            _walk(v, fn, key)
    elif isinstance(node, dict):
        for k, v in node.items():
            _walk(v, fn, k)


def slide_tokens(slide: dict) -> list[str]:
    """Data point ids a slide prints, in order, notes excluded."""
    found: list[str] = []

    def grab(s, _k):
        for m in DP_TOKEN_RE.finditer(s):
            if m.group(1) not in found:
                found.append(m.group(1))
    for k, v in slide.items():
        if k != "notes":
            _walk(v, grab, k)
    return found


def slide_points(slide: dict) -> list[str]:
    """Data point ids a slide shows: its tokens, its "shows", its charts' evidence."""
    found = slide_tokens(slide)
    for i in slide.get("shows") or []:
        if isinstance(i, str) and i not in found:
            found.append(i)
    for fig in slide.get("figures") or []:
        if isinstance(fig, dict):
            for i in fig.get("evidence") or []:
                if isinstance(i, str) and i not in found:
                    found.append(i)
    return found


def usage(spec: dict) -> dict[str, list[int]]:
    """For each data point, the 1-based pages that show it."""
    out: dict[str, list[int]] = {}
    for i, s in enumerate(spec.get("slides") or []):
        if isinstance(s, dict):
            for dp in slide_points(s):
                out.setdefault(dp, []).append(i + 1)
    return out


# ---------- calculations ----------

class CalcError(ValueError):
    pass


def calc_refs(calc: str) -> list[str]:
    out: list[str] = []
    for m in CALC_REF_RE.finditer(calc):
        if m.group(1) not in out:
            out.append(m.group(1))
    return out


_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
        ast.Pow: lambda a, b: a ** b}


def _parse(calc: str):
    names: dict[str, str] = {}

    def name(m):
        names.setdefault(m.group(1), f"v{len(names)}")
        return names[m.group(1)]
    expr = CALC_REF_RE.sub(name, calc)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise CalcError(str(exc)) from exc
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp,
                             ast.Name, ast.Load, ast.USub, ast.UAdd)):
            continue
        if isinstance(node, tuple(_OPS)):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            continue
        raise CalcError(type(node).__name__)
    return tree, {v: k for k, v in names.items()}


def _eval(node, env):
    if isinstance(node, ast.Expression):
        return _eval(node.body, env)
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else v
    return _OPS[type(node.op)](_eval(node.left, env), _eval(node.right, env))


def number(dp: dict) -> float | None:
    v = dp.get("value")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def compute(dp_id: str, points: dict[str, dict], override=None,
            _seen=None) -> float:
    """The value of a data point: its calc evaluated, else its value.

    ``override`` maps ids to values used instead (a low or high case)."""
    override = override or {}
    if dp_id in override:
        return float(override[dp_id])
    dp = points[dp_id]
    if dp.get("calc") is None:
        v = number(dp)
        if v is None:
            raise CalcError(t("{id} has no numeric value", id=dp_id))
        return v
    seen = set(_seen or ()) | {dp_id}
    tree, var_ids = _parse(dp["calc"])
    env = {}
    for var, ref in var_ids.items():
        if ref in seen:
            raise CalcError(t("{id} refers to itself", id=ref))
        env[var] = compute(ref, points, override, seen)
    try:
        return _eval(tree, env)
    except ZeroDivisionError as exc:
        raise CalcError(t("division by zero")) from exc


def leaf_inputs(dp_id: str, points: dict[str, dict], _seen=None) -> list[str]:
    """The non-derived data points a calculation rests on, in order."""
    dp = points.get(dp_id) or {}
    if dp.get("calc") is None:
        return [dp_id]
    seen = set(_seen or ()) | {dp_id}
    out: list[str] = []
    for ref in calc_refs(dp["calc"]):
        if ref in seen or ref not in points:
            continue
        for leaf in leaf_inputs(ref, points, seen):
            if leaf not in out:
                out.append(leaf)
    return out


def is_hole(dp_id: str, points: dict[str, dict]) -> bool:
    """A placeholder, or a calculation that rests on one: it prints "?"."""
    return any((points.get(x) or {}).get("placeholder")
               for x in leaf_inputs(dp_id, points))


def is_estimate(dp_id: str, points: dict[str, dict], _seen=None) -> bool:
    dp = points.get(dp_id) or {}
    if dp.get("estimate") or dp.get("assumption"):
        return True
    if dp.get("calc") is None:
        return False
    seen = set(_seen or ()) | {dp_id}
    return any(is_estimate(r, points, seen) for r in calc_refs(dp["calc"])
               if r not in seen)


def excel_formula(calc: str, refs: dict[str, str]) -> str:
    """calc as an Excel formula, each {id} replaced by its cell reference."""
    body = CALC_REF_RE.sub(lambda m: refs[m.group(1)], calc).replace("**", "^")
    return "=" + body


def _decimals(v) -> int:
    if isinstance(v, int):
        return 0
    s = repr(float(v))
    if "e" in s or "." not in s:
        return 0
    return len(s.split(".")[1].rstrip("0"))


# ---------- formatting ----------

def fmt_number(v) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if float(v).is_integer():
        return f"{int(v):,}"
    return f"{v:,.6f}".rstrip("0").rstrip(".")


def display(dp: dict) -> str:
    if dp.get("placeholder"):
        return "?"
    if dp.get("display") is not None:
        return str(dp["display"])
    return fmt_number(dp.get("value")) + str(dp.get("suffix") or "")


_WIDE_DIGITS = str.maketrans("０１２３４５６７８９．，", "0123456789.,")


def _norm(s: str) -> str:
    return re.sub(r"[,\s]", "", str(s).translate(_WIDE_DIGITS))


def _value_forms(dp: dict) -> list[str]:
    if dp.get("inExcerpt"):
        return [_norm(dp["inExcerpt"])]
    forms = []
    v = dp.get("value")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        forms.append(_norm(fmt_number(v)))
    elif v is not None:
        forms.append(_norm(v))
    if dp.get("display") is not None:
        m = re.search(r"\d[\d,]*(?:\.\d+)?", str(dp["display"]).translate(_WIDE_DIGITS))
        if m:
            forms.append(_norm(m.group(0)))
    return [f for f in forms if f]


def _year(published) -> int | None:
    m = re.match(r"^(\d{4})", str(published or ""))
    return int(m.group(1)) if m else None


# ---------- structural check ----------

def check_spec(spec: dict) -> list[str]:
    """Problems that stop the build: malformed ids, references and calcs."""
    problems: list[str] = []
    tokens_used = any(DP_TOKEN_RE.search(s) for s in _strings(spec.get("slides")))
    if not enabled(spec):
        if tokens_used:
            problems.append(t("{{dp:…}} tokens are used but the spec has "
                              "no 'dataPoints'"))
        return problems
    for key in ("sources", "dataPoints", "claims"):
        if spec.get(key) is not None and not isinstance(spec[key], list):
            problems.append(t("'{key}' must be an array", key=key))
    if problems:
        return problems
    src_ids: set[str] = set()
    for i, s in enumerate(spec.get("sources") or []):
        where = f"sources[{i}]"
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) \
                or not ID_RE.match(s["id"]):
            problems.append(t("{where}: 'id' is missing or not a plain id "
                              "(letters, digits, _ . -)", where=where))
            continue
        if s["id"] in src_ids:
            problems.append(t("{where}: id '{id}' is used twice", where=where,
                              id=s["id"]))
        src_ids.add(s["id"])
        if s.get("tier") is not None and s["tier"] not in TIERS:
            problems.append(t("{where}: tier '{tier}' is not one of {tiers}",
                              where=where, tier=s["tier"], tiers=list(TIERS)))
    claim_ids: set[str] = set()
    for i, c in enumerate(spec.get("claims") or []):
        where = f"claims[{i}]"
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) \
                or not ID_RE.match(c["id"]):
            problems.append(t("{where}: 'id' is missing or not a plain id "
                              "(letters, digits, _ . -)", where=where))
            continue
        where = f"claims[{i}] ({c['id']})"
        if c["id"] in claim_ids:
            problems.append(t("{where}: id '{id}' is used twice", where=where,
                              id=c["id"]))
        claim_ids.add(c["id"])
        if not c.get("sourceId") or not str(c.get("excerpt") or "").strip():
            problems.append(t("{where}: a claim needs 'sourceId' and a "
                              "verbatim 'excerpt'", where=where))
        elif c["sourceId"] not in src_ids:
            problems.append(t("{where}: sourceId '{id}' is not in sources",
                              where=where, id=c["sourceId"]))
    for i, sl in enumerate(spec.get("slides") or []):
        if not isinstance(sl, dict):
            continue
        for cid in cited_claims(sl):
            if cid not in claim_ids:
                problems.append(t("{where}: cites '{id}', which is not in "
                                  "claims", where=f"slides[{i}]", id=cid))
    points: dict[str, dict] = {}
    for i, d in enumerate(spec.get("dataPoints") or []):
        where = f"dataPoints[{i}]"
        if not isinstance(d, dict) or not isinstance(d.get("id"), str) \
                or not ID_RE.match(d["id"]):
            problems.append(t("{where}: 'id' is missing or not a plain id "
                              "(letters, digits, _ . -)", where=where))
            continue
        where = f"dataPoints[{i}] ({d['id']})"
        if d["id"] in points:
            problems.append(t("{where}: id '{id}' is used twice", where=where,
                              id=d["id"]))
        points[d["id"]] = d
        given = _kinds_given(d)
        if d.get("assumption") and d.get("calc") is not None:
            pass  # reported below as two kinds
        if len(given) != 1:
            problems.append(t("{where}: give exactly one of sourceId, calc, "
                              "assumption: true, choice: true or placeholder: "
                              "true (found {found})", where=where,
                              found=given or "-"))
            continue
        k = kind(d)
        if k == "sourced" and d["sourceId"] not in src_ids:
            problems.append(t("{where}: sourceId '{id}' is not in sources",
                              where=where, id=d["sourceId"]))
        if k == "placeholder" and not str(d.get("label") or "").strip():
            problems.append(t("{where}: a placeholder needs a 'label' saying "
                              "what data is needed", where=where))
        if k != "placeholder" and d.get("value") is None:
            problems.append(t("{where}: 'value' is missing", where=where))
        if d.get("range") is not None:
            r = d["range"]
            if not (isinstance(r, list) and len(r) == 2 and all(
                    isinstance(x, (int, float)) and not isinstance(x, bool)
                    for x in r)):
                problems.append(t("{where}: 'range' must be [low, high] "
                                  "numbers", where=where))
        ver = d.get("verified")
        if isinstance(ver, dict) and ver.get("status") not in VERIFY_STATUSES:
            problems.append(t("{where}: verified.status '{status}' is not one "
                              "of {allowed}", where=where,
                              status=ver.get("status"),
                              allowed=list(VERIFY_STATUSES)))
    for i, d in enumerate(spec.get("dataPoints") or []):
        if not (isinstance(d, dict) and d.get("id") in points
                and d.get("calc") is not None and len(_kinds_given(d)) == 1):
            continue
        where = f"dataPoints[{i}] ({d['id']})"
        try:
            _parse(str(d["calc"]))
        except CalcError:
            problems.append(t("{where}: calc '{calc}' is not plain arithmetic "
                              "over {{id}} references (+ - * / ** and "
                              "parentheses)", where=where, calc=d["calc"]))
            continue
        for ref in calc_refs(str(d["calc"])):
            if ref not in points:
                problems.append(t("{where}: calc refers to '{id}', which is "
                                  "not a data point", where=where, id=ref))
        cycle = _cycle(d["id"], points, [])
        if cycle:
            problems.append(t("{where}: calc refers to itself (through "
                              "{path})", where=where, path=" → ".join(cycle)))
    for i, s in enumerate(spec.get("slides") or []):
        if not isinstance(s, dict):
            continue
        where = slide_ref(s, i)
        for dp in slide_tokens(s):
            if dp not in points:
                problems.append(t("{where}: {{{{dp:{id}}}}} is not a data point",
                                  where=where, id=dp))
        for dp in s.get("shows") or []:
            if dp not in points:
                problems.append(t("{where}: shows '{id}', which is not a data "
                                  "point", where=where, id=dp))
        for fig in s.get("figures") or []:
            if isinstance(fig, dict):
                for dp in fig.get("evidence") or []:
                    if dp not in points:
                        problems.append(t("{where}: evidence '{id}' is not a "
                                          "data point", where=where, id=dp))
    return problems


def _cycle(dp_id, points, path):
    if dp_id in path:
        return path[path.index(dp_id):] + [dp_id]
    d = points.get(dp_id) or {}
    if d.get("calc") is None:
        return None
    try:
        refs = calc_refs(str(d["calc"]))
    except Exception:  # noqa: BLE001
        return None
    for ref in refs:
        if ref in points:
            c = _cycle(ref, points, path + [dp_id])
            if c:
                return c
    return None


def _strings(node) -> list[str]:
    out: list[str] = []
    _walk(node, lambda s, _k: out.append(s))
    return out


# ---------- audit ----------

_LINE_NUMBER_RE = re.compile(r"^\s*\d+[.)、]\s")
_NUM_RE = re.compile(r"(?<![A-Za-z0-9_.#])\d[\d,]*(?:\.\d+)?")
_COUNTER_RE = re.compile(
    r"^\s*(つ|個|点|件|社|段階|項目|種類|案|カ条|か条|要因|施策|ステップ|"
    r"[a-z]+s\b)")
_DATE_UNIT_RE = re.compile(r"^\s*(月|日|時|分|:|章|節|部|弾|期|回目|番目|位)")
_ORDINAL_BEFORE_RE = re.compile(
    r"(第|step|phase|stage|ステップ|フェーズ|p\.|page|no\.|ver\.?|version|"
    r"v)\s*$", re.I)


def bare_numbers(text: str, plain: set[str]) -> list[str]:
    """Numbers in shown text that are data, not names, dates or counts."""
    s = DP_TOKEN_RE.sub("", text)
    s = SHEET_TOKEN_RE.sub("", s)
    s = re.sub(r"\]\([^)]*\)", "]", s)          # [text](#12) link targets
    s = re.sub(r"#[0-9A-Fa-f]{6}\b", "", s)      # colours in rich text
    s = s.translate(_WIDE_DIGITS)
    found = []
    for line in s.split("\n"):
        line = _LINE_NUMBER_RE.sub(" ", line)
        for m in _NUM_RE.finditer(line):
            raw = m.group(0).rstrip(",.")
            if raw in plain or raw.replace(",", "") in plain:
                continue
            before, after = line[:m.start()], line[m.end():]
            val = raw.replace(",", "")
            if re.fullmatch(r"(19|20)\d\d", val) and not after.startswith(("%", "％")):
                continue                         # a year
            if _DATE_UNIT_RE.match(after) or _ORDINAL_BEFORE_RE.search(before):
                continue
            try:
                small = float(val) <= 10
            except ValueError:
                small = False
            if small and _COUNTER_RE.match(after):
                continue                         # a count word; storyline audit
            found.append(raw)
    return found


def _texts_of_slide(slide: dict) -> list[tuple[str, str]]:
    """(part, text) pairs a reader sees on a slide, figures included."""
    out: list[tuple[str, str]] = []
    for key in ("title", "subtitle"):
        if isinstance(slide.get(key), str):
            out.append((key, slide[key]))
    for key in ("body", "bodies"):
        if slide.get(key) is not None:
            out += [("body", s) for s in _strings(slide[key])]
    for fig in slide.get("figures") or []:
        if not isinstance(fig, dict) or fig.get("type") in NOT_CLAIMS:
            continue
        if fig.get("evidence"):
            continue                  # its numbers are declared data points
        part = f"figure {fig.get('type')}"

        def grab(s, k, _part=part):
            if k not in SKIP_KEYS:
                out.append((_part, s))
        for k, v in fig.items():
            if k not in SKIP_KEYS:
                _walk(v, grab, k)
    return out


def slide_text(slide: dict) -> str:
    return "\n".join(s for _p, s in _texts_of_slide(slide))


def _source_notes(slide: dict) -> list[dict]:
    return [f for f in slide.get("figures") or []
            if isinstance(f, dict) and f.get("type") == "source_note"]


def _sources_behind(dp_id: str, points: dict[str, dict]) -> list[str]:
    out = []
    for leaf in leaf_inputs(dp_id, points):
        sid = (points.get(leaf) or {}).get("sourceId")
        if sid and sid not in out:
            out.append(sid)
    return out


def mode(spec: dict) -> str | None:
    st = spec.get("storyline")
    if isinstance(st, dict):
        return st.get("mode", "full")
    return None


def audit_split(spec: dict, today: _dt.date | None = None
                ) -> tuple[list[str], list[str]]:
    """(blocking, advice) findings for an evidence spec; ([], []) otherwise."""
    if not enabled(spec):
        return [], []
    today = today or _dt.date.today()
    blocking: list[str] = []
    advice: list[str] = []
    points = data_points(spec)
    srcs = sources(spec)
    used = usage(spec)
    plain = {str(x) for x in spec.get("plainNumbers") or []}

    # A source nobody cites is either dead weight or a citation the slide
    # forgot: the claim it backs is then on a page without its source
    cl = claims(spec)
    cites = {c for sl in spec.get("slides") or [] if isinstance(sl, dict)
             for c in cited_claims(sl)}
    behind = {sid for x in used if x in points
              for sid in _sources_behind(x, points)}
    behind |= {cl[c].get("sourceId") for c in cites if c in cl}
    for sid in srcs:
        if sid not in behind:
            advice.append(t("{where}: declared but cited by no number or "
                            "claim on any slide", where=f"sources ({sid})"))
    for cid in cl:
        if cid not in cites:
            advice.append(t("{where}: no slide cites this claim (add its id "
                            "to a source_note's 'cite')",
                            where=f"claims ({cid})"))

    for sid, s in srcs.items():
        where = f"sources ({sid})"
        if s.get("url") and not s.get("accessed"):
            blocking.append(t("{where}: a web source needs 'accessed' "
                              "(YYYY-MM-DD)", where=where))
        tier = s.get("tier")
        if tier == "T4":
            blocking.append(t("{where}: a T4 source (blog, vendor claim, "
                              "aggregator) cannot carry a number. Find the "
                              "original", where=where))
        elif tier == "T3":
            advice.append(t("{where}: a T3 source reports someone else's "
                            "number; cite the original if you can open it",
                            where=where))
        elif tier is None and s.get("url"):
            advice.append(t("{where}: no 'tier' (T1 statistics/regulators/"
                            "filings … T4 blogs); say how strong the source "
                            "is", where=where))
        year = _year(s.get("published"))
        if year and today.year - year >= STALE_YEARS and not s.get("stillValid"):
            advice.append(t("{where}: published {published}, {years} years "
                            "ago. Use the latest edition, or say in "
                            "'stillValid' why it still holds", where=where,
                            published=s["published"], years=today.year - year))

    placeholders: list[str] = []
    for dp_id, d in points.items():
        where = f"dataPoints ({dp_id})"
        k = kind(d)
        if k == "sourced":
            excerpt = str(d.get("excerpt") or "")
            if not excerpt.strip():
                blocking.append(t("{where}: no verbatim 'excerpt' copied from "
                                  "the source", where=where))
            else:
                forms = _value_forms(d)
                if forms and not any(f in _norm(excerpt) for f in forms):
                    blocking.append(t(
                        "{where}: the value {value} does not appear in its "
                        "excerpt. Quote the passage that holds it, or give "
                        "'inExcerpt' for how the source writes it",
                        where=where, value=display(d)))
            if not str(d.get("locator") or "").strip():
                blocking.append(t("{where}: no 'locator' (page, table, "
                                  "section) saying where in the source it is",
                                  where=where))
            ver = d.get("verified")
            if isinstance(ver, dict) and ver.get("status") in (
                    "not_found", "unreachable", "unreadable"):
                advice.append(t("{where}: the last re-check did not find the "
                                "excerpt ({status}, {at}). Re-quote the "
                                "passage, correct the value or replace the "
                                "source", where=where, status=ver["status"],
                                at=ver.get("at", "?")))
        if k == "derived" and not is_hole(dp_id, points):
            try:
                got = compute(dp_id, points)
            except CalcError as exc:
                blocking.append(t("{where}: calc cannot be computed ({error})",
                                  where=where, error=exc))
            else:
                v = number(d)
                if v is not None:
                    tol = d.get("tolerance")
                    if tol is None:
                        tol = 0.5 * 10 ** -_decimals(d["value"]) + 1e-9
                    if abs(got - v) > tol:
                        blocking.append(t("{where}: calc gives {got}, but the "
                                          "value is {value}", where=where,
                                          got=round(got, 6), value=d["value"]))
        if d.get("estimate") or (k == "assumption"):
            if k != "assumption" and not d.get("assumptions"):
                blocking.append(t("{where}: an estimate needs 'assumptions' "
                                  "(every assumption it rests on)", where=where))
            if not str(d.get("basis") or "").strip():
                blocking.append(t("{where}: an estimate needs a one-line "
                                  "'basis' to show on the slide", where=where))
        if d.get("estimate") and k == "derived":
            leaves = leaf_inputs(dp_id, points)
            if len(leaves) >= 3:
                missing = [x for x in leaves
                           if (points.get(x) or {}).get("range") is None
                           and not (points.get(x) or {}).get("placeholder")]
                if missing:
                    blocking.append(t(
                        "{where}: an estimate on {n} inputs needs a 'range' "
                        "[low, high] on each input ({missing}), so the "
                        "workbook can show what moves it", where=where,
                        n=len(leaves), missing=", ".join(missing)))
        if k == "choice" and not str(d.get("basis") or "").strip():
            blocking.append(t("{where}: a choice needs a 'basis' saying why "
                              "this value", where=where))
        if k == "placeholder":
            placeholders.append(f"{dp_id} ({d.get('label')})")
        if dp_id not in used and not _is_input_of_used(dp_id, points, used):
            advice.append(t("{where}: '{id}' is not shown on any slide",
                            where=where, id=dp_id))

    # An outline ledger ("outline": true) lists a code-built deck's pages by
    # title and the numbers each shows ("shows"); it has no figures, so the
    # drawing checks below do not apply to it.
    outline = bool(spec.get("outline"))
    for i, s in enumerate(spec.get("slides") or []):
        if not isinstance(s, dict):
            continue
        where = slide_ref(s, i)
        if outline:
            for n in bare_numbers(str(s.get("title") or ""), plain):
                blocking.append(t("{where}: the number '{number}' in the "
                                  "title has no data point; write it as "
                                  "{{{{dp:ID}}}}", where=where, number=n))
            continue
        shown = [x for x in slide_points(s) if x in points]
        sourced = [x for x in shown if not is_hole(x, points)
                   and _sources_behind(x, points)]
        notes = _source_notes(s)
        if sourced and not notes:
            blocking.append(t("{where}: the slide shows sourced numbers "
                              "({ids}) but has no source_note figure "
                              "(\"source\": \"auto\" composes it)", where=where,
                              ids=", ".join(sourced)))
        auto = any(f.get("source") == "auto" for f in notes)
        text = slide_text(s) + "\n" + "\n".join(
            str(f.get("source", "")) + "\n" + "\n".join(map(str, f.get("notes") or []))
            for f in notes)
        for x in shown:
            if is_estimate(x, points) and not auto:
                basis = str(points[x].get("basis") or "")
                if basis and basis not in text:
                    blocking.append(t(
                        "{where}: the slide shows the estimate '{id}' but "
                        "neither an automatic source note nor the slide text "
                        "gives its basis ('{basis}')", where=where, id=x,
                        basis=basis))
        holes = [x for x in shown if is_hole(x, points)]
        has_sticker = any(isinstance(f, dict) and f.get("type") == "data_needed"
                          for f in s.get("figures") or [])
        if holes and not has_sticker:
            blocking.append(t("{where}: the slide shows '?' for {ids} but has "
                              "no data_needed sticker", where=where,
                              ids=", ".join(holes)))
        for fig in s.get("figures") or []:
            # A chart whose numbers are written out, not tokens, keeps
            # printing them after its data point becomes a hole.
            fig_holes = [x for x in (fig.get("evidence") or [])
                         if isinstance(fig, dict) and x in points
                         and is_hole(x, points)]
            if fig_holes:
                strings: list[str] = []
                for k, v in fig.items():
                    if k not in SKIP_KEYS:
                        _walk(v, lambda st, _k: strings.append(st), k)
                if not any("?" in st or "{{dp:" in st for st in strings):
                    blocking.append(t(
                        "{where}: {figure} plots {ids}, which have no value "
                        "yet, but shows no '?': the numbers it still prints "
                        "have no source", where=where, figure=fig["type"],
                        ids=", ".join(fig_holes)))
            if isinstance(fig, dict) and fig.get("type") in CHART_TYPES \
                    and not fig.get("evidence"):
                blocking.append(t("{where}: {figure} plots numbers but lists "
                                  "no 'evidence' data points", where=where,
                                  figure=fig["type"]))
        for part, txt in _texts_of_slide(s):
            for n in bare_numbers(txt, plain):
                if part == "title":
                    blocking.append(t("{where}: the number '{number}' in the "
                                      "title has no data point; write it as "
                                      "{{{{dp:ID}}}}", where=where, number=n))
                else:
                    advice.append(t("{where}: the number '{number}' has no "
                                    "data point; write it as {{{{dp:ID}}}} (or "
                                    "add it to 'plainNumbers' if it is a name, "
                                    "not data)", where=f"{where} {part}",
                                    number=n))

    if placeholders:
        msg = t("{n} number(s) still have no source: {items}",
                n=len(placeholders), items="; ".join(placeholders))
        (blocking if mode(spec) == "full" else advice).append(msg)
    return blocking, advice


def _is_input_of_used(dp_id, points, used) -> bool:
    return any(dp_id in leaf_inputs(u, points) or
               dp_id in calc_refs(str((points.get(u) or {}).get("calc") or ""))
               for u in used if u in points)


def audit(spec: dict) -> list[str]:
    blocking, advice = audit_split(spec)
    return blocking + advice


# ---------- filling the spec in ----------

def _cite(src: dict, lang: str) -> str:
    title = str(src.get("title") or src.get("id"))
    pub = str(src.get("publisher") or "").strip()
    when = str(src.get("published") or "").strip()
    if lang == "ja":
        s = f"{pub}「{title}」" if pub else f"「{title}」"
        return s + (f"（{when}）" if when else "")
    s = f"{pub}, {title}" if pub else title
    return s + (f" ({when})" if when else "")


def compose_source(slide: dict, spec: dict, lang: str) -> tuple[str, list[str]]:
    """The citation line and notes for a slide's automatic source note."""
    points = data_points(spec)
    srcs = sources(spec)
    cited: list[str] = []
    notes: list[str] = []
    from slide_templates import resolve_label
    mark = resolve_label("pages.note_mark", lang)
    sep = resolve_label("pages.source_separator", lang)
    colon = resolve_label("pages.note_colon", lang)
    for x in slide_points(slide):
        if x not in points:
            continue
        for sid in _sources_behind(x, points):
            if sid not in cited:
                cited.append(sid)
        d = points[x]
        if d.get("basis") and (is_estimate(x, points) or kind(d) == "choice"):
            label = d.get("label") or x
            key = "pages.choice" if kind(d) == "choice" else "pages.estimate"
            word = resolve_label(key, lang).format(label=label)
            notes.append(f"{mark}{word}{colon}{d['basis']}")
        for leaf in [x] + leaf_inputs(x, points):
            hole = points.get(leaf) or {}
            if kind(hole) == "placeholder" and hole.get("where"):
                word = resolve_label("pages.data_pending", lang).format(
                    label=hole.get("label") or leaf)
                note = f"{mark}{word}{colon}{hole['where']}"
                if note not in notes:
                    notes.append(note)
        for leaf in leaf_inputs(x, points):
            ver = (points.get(leaf) or {}).get("verified")
            if isinstance(ver, dict) and ver.get("status") == "not_found":
                label = points[leaf].get("label") or leaf
                why = resolve_label("pages.recheck_not_found", lang)
                note = f"{mark}{label}{colon}{why}"
                if note not in notes:
                    notes.append(note)
    cl = claims(spec)
    for cid in cited_claims(slide):
        sid = (cl.get(cid) or {}).get("sourceId")
        if sid and sid not in cited:
            cited.append(sid)
    line = sep.join(_cite(srcs[s], lang) for s in cited if s in srcs)
    return line, notes


def substitute(spec: dict) -> dict:
    """The spec with {{dp:ID}} printed and automatic source notes composed."""
    if not enabled(spec):
        return spec
    points = data_points(spec)
    out = copy.deepcopy(spec)

    def fill(node):
        if isinstance(node, str):
            return DP_TOKEN_RE.sub(
                lambda m: ("?" if is_hole(m.group(1), points)
                           else display(points[m.group(1)]))
                if m.group(1) in points else m.group(0), node)
        if isinstance(node, list):
            return [fill(v) for v in node]
        if isinstance(node, dict):
            return {k: fill(v) for k, v in node.items()}
        return node

    for i, s in enumerate(out.get("slides") or []):
        if not isinstance(s, dict):
            continue
        lang = s.get("lang") or spec.get("lang") or "ja"
        for fig in s.get("figures") or []:
            if isinstance(fig, dict) and fig.get("type") == "source_note" \
                    and fig.get("source") == "auto":
                line, notes = compose_source(s, spec, lang)
                fig["notes"] = list(fig.get("notes") or []) + notes
                # No document to cite but notes to give: show the notes only
                fig["source"] = line or ("" if fig["notes"] else "—")
                # The author places the note without knowing how many
                # lines it will get: keep its bottom where a one-line note
                # would end, and let the rest grow upward.
                fig.setdefault("growUp", True)
            if isinstance(fig, dict) and fig.get("type") == "source_note":
                fig.pop("cite", None)   # read above; not a drawing argument
        out["slides"][i] = fill(s)
    return out


# ---------- grades (for the workbook) ----------

GRADES = {
    "A": "sourced, excerpt re-found in the source",
    "B": "sourced, not re-checked yet",
    "C": "weak: second-hand (T3) or not re-found at the last re-check",
    "E": "estimate: rests on stated assumptions",
    "D": "decision: a value the deck proposes (a pilot size, a threshold)",
    "?": "placeholder: data still needed",
}


def grade(dp_id: str, spec: dict) -> str:
    points = data_points(spec)
    srcs = sources(spec)
    d = points.get(dp_id) or {}
    k = kind(d)
    if k == "placeholder" or is_hole(dp_id, points):
        return "?"
    if k == "choice":
        return "D"
    if is_estimate(dp_id, points):
        return "E"
    if k == "derived":
        order = "ABDCE?"
        worst = "A"
        for leaf in leaf_inputs(dp_id, points):
            g = grade(leaf, spec)
            if order.index(g) > order.index(worst):
                worst = g
        return worst
    ver = d.get("verified") or {}
    if ver.get("status") in ("not_found", "unreachable", "unreadable"):
        return "C"
    if (srcs.get(d.get("sourceId")) or {}).get("tier") == "T3":
        return "C"
    if ver.get("status") == "found":
        return "A"
    return "B"
