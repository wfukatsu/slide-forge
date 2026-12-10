#!/usr/bin/env python3
"""Storyline and decision audit for a deck spec.

A spec opts in with a top-level ``"storyline"`` block: the governing thought
(one sentence that answers the decision), the executive-summary items, each
of which becomes a section, and the slides under each. A spec that has to
hold up in front of a decision maker adds ``"decisionAudit"``: the
constraints, the strongest alternative, the failure threshold, a base and a
stress case, the decision gates and how each finding was triaged.
``references/evidence.md`` is the authoring guide.

What can be checked from the spec alone is checked here, so
``build_deck.py --dry-run --strict`` stops a deck whose story no longer
holds together:

- every content slide sits under exactly one section (or the appendix),
  and the sections run in deck order;
- every content slide has an action title: no longer than TITLE_MAX_EM
  full-width equivalents, no closing period, not a bare label
  ("…について", "Overview");
- a count word in a title ("3つの施策", "three levers") matches a list of
  that length on the slide;
- a number printed in a title ({{dp:ID}}) is shown elsewhere on the slide
  too, or is calculated from numbers that are;
- so_what boxes close at most SO_WHAT_SHARE of content slides and never
  three in a row;
- the decision audit is complete, its gates sit on main-deck slides and
  every finding it kept for the body names the slide it went to.

What only a reader can judge (is the title an implication rather than a
readout of the chart? do the titles alone tell the argument? is the tree
MECE?) is the QA checklist in ``references/evidence.md``.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
from _text import em  # noqa: E402
import evidence  # noqa: E402

MODES = ("full", "ghost")
TITLE_MAX_EM = 40
MESSAGE_MAX_EM = 70
SECTIONS_MIN, SECTIONS_MAX = 3, 5
SO_WHAT_SHARE = 0.2
GATES_MIN, GATES_MAX = 2, 5
TRIAGE = ("body", "backup", "drop")
# Layout roles that frame the story rather than argue it.
FRAME_ROLE_RE = re.compile(r"^(COVER|TITLE|SECTION|SUB_SECTION|CLOSING|"
                           r"CLOSE_PAGE|AGENDA|END)(_\d+)?$")
LABEL_ENDINGS = ("について", "の概要", "概要", "一覧", "の比較", "まとめ",
                 "のご紹介", "紹介", "overview", "summary", "agenda",
                 "introduction", "background")
_KANJI_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
              "八": 8, "九": 9, "十": 10}
_EN_NUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
           "eight": 8, "nine": 9, "ten": 10}
_JA_COUNT_RE = re.compile(
    r"([0-9０-９]+|[一二三四五六七八九十])\s*(?:つ|個|点|件|段階|項目|種類|案|"
    r"カ条|か条|要因|施策|ステップ|領域|課題|打ち手|レバー|柱)")
_EN_COUNT_RE = re.compile(
    r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten)\s+(?:\w+\s+)?"
    r"(moves|levers|steps|reasons|options|risks|actions|priorities|ways|"
    r"pillars|phases|issues|drivers|gaps|bets|questions|scenarios)\b", re.I)
# Keys whose array length is "how many items" a figure shows.
LIST_KEYS = ("items", "steps", "points", "rows", "cards", "columns", "stages",
             "levels", "nodes", "children", "events", "phases", "titles",
             "slides", "people", "options", "layers", "entries")

register({
    "'storyline' must be an object": "'storyline' はオブジェクトである必要があります",
    "storyline.mode must be one of {modes}":
        "storyline.mode は {modes} のいずれかです",
    "storyline.sections must be an array of {{message, slides}}":
        "storyline.sections は {{message, slides}} の配列である必要があります",
    "storyline.{where}: '{ref}' is not a slide (give a slide 'id' or a "
    "1-based page number)":
        "storyline.{where}: '{ref}' に当たるスライドがありません（スライドの "
        "'id' か 1 始まりのページ番号を書いてください）",
    "'decisionAudit' must be an object":
        "'decisionAudit' はオブジェクトである必要があります",
    "slides[{i}]: slide id '{id}' is used twice":
        "slides[{i}]: スライド id '{id}' が重複しています",
    # findings
    "storyline: no 'governingThought' — the one sentence that answers the "
    "decision":
        "storyline: 'governingThought'（判断への答えを 1 文で）がありません",
    "storyline: {n} sections; the executive summary carries {lo}–{hi} items, "
    "each a section":
        "storyline: 章が {n} 個です。エグゼクティブサマリーは {lo}〜{hi} 項目"
        "で、各項目が 1 章になります",
    "storyline.{where}: the message is {width:g} wide (limit {limit}); one "
    "so-what sentence of two lines at most":
        "storyline.{where}: メッセージが全角 {width:g} 文字分あります（上限 "
        "{limit}）。2 行以内の示唆 1 文にしてください",
    "storyline.{where}: the message is empty": "storyline.{where}: メッセージが空です",
    "storyline.sections[{i}]: no slides": "storyline.sections[{i}]: スライドがありません",
    "{where}: a content slide under no section (list it in a section, the "
    "appendix or 'frame')":
        "{where}: どの章にも属さない本文スライドです（章・appendix・frame の"
        "いずれかに入れてください）",
    "{where}: listed under more than one section ({sections})":
        "{where}: 複数の章に入っています（{sections}）",
    "{where}: out of order — section {got} comes after section {prev} in "
    "the deck":
        "{where}: 順序が崩れています。デッキ上で章 {got} が章 {prev} の後に"
        "来ています",
    "{where}: a content slide with no action title":
        "{where}: アクションタイトルのない本文スライドです",
    "{where}: the title is {width:g} wide (limit {limit}); keep the "
    "judgment, cut the rest":
        "{where}: タイトルが全角 {width:g} 文字分あります（上限 {limit}）。"
        "判断だけを残して短くしてください",
    "{where}: the title ends with a period; an action title has none":
        "{where}: タイトルが句点で終わっています。アクションタイトルには"
        "付けません",
    "{where}: the title '{title}' reads as a label; say what the slide "
    "proves":
        "{where}: タイトル '{title}' が見出しのままです。このスライドが示す"
        "判断を書いてください",
    "{where}: the title counts {n} ('{word}') but no list on the slide has "
    "{n} items (found {found})":
        "{where}: タイトルは {n} 個（'{word}'）と言っていますが、スライド上に "
        "{n} 項目のリストがありません（あるのは {found}）",
    "{where}: the title's number {{{{dp:{id}}}}} is not shown on the slide "
    "nor calculated from numbers that are":
        "{where}: タイトルの数字 {{{{dp:{id}}}}} がスライド上になく、スライド"
        "上の数字から計算したものでもありません",
    "so_what closes {n} of {total} content slides (limit {share:.0%}); let "
    "titles or sidebars carry the rest":
        "so_what が本文 {total} 枚中 {n} 枚にあります（上限 {share:.0%}）。"
        "残りはタイトルやサイドバーに任せてください",
    "{where}: the third so_what in a row; vary how slides close":
        "{where}: so_what が 3 枚続いています。締め方を変えてください",
    "storyline.requireDecisionAudit is set but the spec has no "
    "'decisionAudit'":
        "storyline.requireDecisionAudit が指定されていますが 'decisionAudit' "
        "がありません",
    "decisionAudit: no '{key}' ({what})":
        "decisionAudit: '{key}'（{what}）がありません",
    "decisionAudit.gates: {n} gates (give {lo}–{hi}: metric, threshold, "
    "when, action)":
        "decisionAudit.gates: ゲートが {n} 個です（{lo}〜{hi} 個。指標・閾値"
        "・確認時期・超えたときの対応）",
    "decisionAudit.gates[{i}]: no '{key}'":
        "decisionAudit.gates[{i}]: '{key}' がありません",
    "decisionAudit.gates[{i}]: the gate must sit on a main-deck slide "
    "('slide'), not in the appendix":
        "decisionAudit.gates[{i}]: ゲートは付録ではなく本編のスライド"
        "（'slide'）に載せてください",
    "decisionAudit.findings[{i}]: triage '{got}' is not one of {allowed}":
        "decisionAudit.findings[{i}]: triage '{got}' は {allowed} のいずれ"
        "かです",
    "decisionAudit.findings[{i}]: a 'body' finding names the slide it "
    "changed ('slides')":
        "decisionAudit.findings[{i}]: 'body' の指摘は反映先のスライド"
        "（'slides'）を書いてください",
    "decisionAudit.findings[{i}]: a 'backup' finding names its appendix "
    "slide ('slides')":
        "decisionAudit.findings[{i}]: 'backup' の指摘は付録のスライド"
        "（'slides'）を書いてください",
    "decisionAudit.findings[{i}]: a 'drop' finding says why ('reason')":
        "decisionAudit.findings[{i}]: 'drop' の指摘には理由（'reason'）を"
        "書いてください",
    "decisionAudit.cases: the stress case does not hold — say what the "
    "decision maker must approve to close the gap ('closeTheGap')":
        "decisionAudit.cases: ストレスケースで推奨が成り立ちません。ギャップ"
        "を埋めるために意思決定者が承認すべきことを 'closeTheGap' に書いて"
        "ください",
    "every constraint and known cost, with the headline recomputed":
        "制約と既知のコストをすべて。見出しの数字はそれを入れて再計算",
    "the option a sceptic would propose, tested with the same numbers":
        "懐疑的な人が出す代案。同じ数字で検証",
    "the input the answer is most sensitive to, and where it breaks":
        "答えが最も敏感な入力と、推奨が崩れる値",
    "the headline number in a base and a stress case":
        "見出しの数字のベースケースとストレスケース",
    "2–5 decision gates": "判断ゲート 2〜5 個",
})


# ---------- slides ----------

def _ids(spec: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for i, s in enumerate(spec.get("slides") or []):
        if isinstance(s, dict) and isinstance(s.get("id"), str):
            out.setdefault(s["id"], i)
    return out


def resolve(ref, spec: dict) -> int | None:
    """A slide reference (id or 1-based page) as a 0-based index."""
    n = len(spec.get("slides") or [])
    if isinstance(ref, bool):
        return None
    if isinstance(ref, int):
        return ref - 1 if 1 <= ref <= n else None
    if isinstance(ref, str):
        return _ids(spec).get(ref)
    return None


def _refs(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def frame_slides(spec: dict) -> set[int]:
    """Slides that frame the story (cover, dividers, closing, summary)."""
    st = spec.get("storyline") or {}
    out = {0}
    for i, s in enumerate(spec.get("slides") or []):
        if isinstance(s, dict) and FRAME_ROLE_RE.match(str(s.get("layout", ""))):
            out.add(i)
    for ref in _refs(st.get("frame")):
        idx = resolve(ref, spec)
        if idx is not None:
            out.add(idx)
    return out


def appendix_slides(spec: dict) -> set[int]:
    st = spec.get("storyline") or {}
    return {i for i in (resolve(r, spec) for r in _refs(st.get("appendix")))
            if i is not None}


def title_of(slide: dict) -> str:
    """The slide's action title: the title, else a governing_message figure."""
    if isinstance(slide.get("title"), str) and slide["title"].strip():
        return slide["title"]
    for fig in slide.get("figures") or []:
        if isinstance(fig, dict) and fig.get("type") == "governing_message":
            return str(fig.get("text") or "")
    return ""


def _shown_title(title: str, spec: dict) -> str:
    points = evidence.data_points(spec)
    return evidence.DP_TOKEN_RE.sub(
        lambda m: ("?" if evidence.is_hole(m.group(1), points)
                   else evidence.display(points[m.group(1)]))
        if m.group(1) in points else "0", title)


# ---------- structural check ----------

def check_spec(spec: dict) -> list[str]:
    problems: list[str] = []
    # Slide ids matter only to the blocks that refer to them; a spec without
    # any of them is left alone.
    if not (isinstance(spec.get("storyline"), dict) or "decisionAudit" in spec
            or evidence.enabled(spec)):
        return problems
    seen: dict[str, int] = {}
    for i, s in enumerate(spec.get("slides") or []):
        if isinstance(s, dict) and isinstance(s.get("id"), str):
            if s["id"] in seen:
                problems.append(t("slides[{i}]: slide id '{id}' is used twice",
                                  i=i, id=s["id"]))
            seen[s["id"]] = i
    st = spec.get("storyline")
    if st is None:
        if spec.get("decisionAudit") is not None and \
                not isinstance(spec["decisionAudit"], dict):
            problems.append(t("'decisionAudit' must be an object"))
        return problems
    if not isinstance(st, dict):
        return problems + [t("'storyline' must be an object")]
    if st.get("mode", "full") not in MODES:
        problems.append(t("storyline.mode must be one of {modes}",
                          modes=list(MODES)))
    sections = st.get("sections")
    if sections is not None and not (isinstance(sections, list) and all(
            isinstance(x, dict) for x in sections)):
        problems.append(t("storyline.sections must be an array of "
                          "{{message, slides}}"))
        sections = []
    for i, sec in enumerate(sections or []):
        for ref in _refs(sec.get("slides")):
            if resolve(ref, spec) is None:
                problems.append(t("storyline.{where}: '{ref}' is not a slide "
                                  "(give a slide 'id' or a 1-based page "
                                  "number)", where=f"sections[{i}]", ref=ref))
    for key in ("appendix", "frame"):
        for ref in _refs(st.get(key)):
            if resolve(ref, spec) is None:
                problems.append(t("storyline.{where}: '{ref}' is not a slide "
                                  "(give a slide 'id' or a 1-based page "
                                  "number)", where=key, ref=ref))
    da = spec.get("decisionAudit")
    if da is not None and not isinstance(da, dict):
        problems.append(t("'decisionAudit' must be an object"))
    return problems


# ---------- audit ----------

def _list_lengths(slide: dict) -> list[int]:
    out: list[int] = []
    body = slide.get("body")
    if isinstance(body, list):
        top = [x for x in body if isinstance(x, str) and x.strip()
               and not x.startswith((" ", "\t", "　"))]
        out.append(len(top))
    if isinstance(slide.get("bodies"), list):
        out.append(len([b for b in slide["bodies"] if b is not None]))

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in LIST_KEYS and isinstance(v, list):
                    out.append(len(v))
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    for fig in slide.get("figures") or []:
        if isinstance(fig, dict):
            walk(fig)
            if fig.get("type") in ("mece_tree",) and isinstance(fig.get("tree"), dict):
                out.append(len(fig["tree"].get("children") or []))
    return out


def _count_words(title: str) -> list[tuple[int, str]]:
    out = []
    for m in _JA_COUNT_RE.finditer(title):
        raw = m.group(1).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
        n = int(raw) if raw.isdigit() else _KANJI_NUM.get(raw)
        if n:
            out.append((n, m.group(0)))
    for m in _EN_COUNT_RE.finditer(title):
        raw = m.group(1).lower()
        n = int(raw) if raw.isdigit() else _EN_NUM.get(raw)
        if n:
            out.append((n, m.group(0)))
    return out


def _has_so_what(slide: dict) -> bool:
    return any(isinstance(f, dict) and f.get("type") == "so_what"
               for f in slide.get("figures") or [])


def audit_split(spec: dict) -> tuple[list[str], list[str]]:
    """(blocking, advice) findings for a storyline spec; ([], []) otherwise."""
    st = spec.get("storyline")
    blocking: list[str] = []
    advice: list[str] = []
    if not isinstance(st, dict):
        if isinstance(spec.get("decisionAudit"), dict):
            blocking += _decision_findings(spec, set())
        return blocking, advice
    slides = spec.get("slides") or []
    frame = frame_slides(spec)
    appendix = appendix_slides(spec)
    title_max = st.get("titleMaxEm", TITLE_MAX_EM)

    gt = str(st.get("governingThought") or "").strip()
    if not gt:
        blocking.append(t("storyline: no 'governingThought' — the one sentence "
                          "that answers the decision"))
    elif em(gt) > MESSAGE_MAX_EM:
        blocking.append(t("storyline.{where}: the message is {width:g} wide "
                          "(limit {limit}); one so-what sentence of two lines "
                          "at most", where="governingThought", width=em(gt),
                          limit=MESSAGE_MAX_EM))
    sections = [s for s in st.get("sections") or [] if isinstance(s, dict)]
    if not SECTIONS_MIN <= len(sections) <= SECTIONS_MAX:
        blocking.append(t("storyline: {n} sections; the executive summary "
                          "carries {lo}–{hi} items, each a section",
                          n=len(sections), lo=SECTIONS_MIN, hi=SECTIONS_MAX))
    owner: dict[int, list[int]] = {}
    for i, sec in enumerate(sections):
        msg = str(sec.get("message") or "").strip()
        where = f"sections[{i}]"
        if not msg:
            blocking.append(t("storyline.{where}: the message is empty",
                              where=where))
        elif em(msg) > MESSAGE_MAX_EM:
            blocking.append(t("storyline.{where}: the message is {width:g} "
                              "wide (limit {limit}); one so-what sentence of "
                              "two lines at most", where=where, width=em(msg),
                              limit=MESSAGE_MAX_EM))
        refs = _refs(sec.get("slides"))
        if not refs:
            blocking.append(t("storyline.sections[{i}]: no slides", i=i))
        for ref in refs:
            idx = resolve(ref, spec)
            if idx is not None:
                owner.setdefault(idx, []).append(i + 1)

    content = [i for i in range(len(slides))
               if i not in frame and i not in appendix]
    prev_section = 0
    for i in content:
        s = slides[i]
        if not isinstance(s, dict):
            continue
        where = evidence.slide_ref(s, i)
        secs = owner.get(i, [])
        if not secs:
            blocking.append(t("{where}: a content slide under no section (list "
                              "it in a section, the appendix or 'frame')",
                              where=where))
        elif len(secs) > 1:
            blocking.append(t("{where}: listed under more than one section "
                              "({sections})", where=where,
                              sections=", ".join(map(str, secs))))
        elif secs[0] < prev_section:
            blocking.append(t("{where}: out of order — section {got} comes "
                              "after section {prev} in the deck", where=where,
                              got=secs[0], prev=prev_section))
        else:
            prev_section = secs[0]

    points = evidence.data_points(spec)
    for i in content + sorted(appendix):
        s = slides[i]
        if not isinstance(s, dict):
            continue
        where = evidence.slide_ref(s, i)
        raw = title_of(s)
        if not raw.strip():
            blocking.append(t("{where}: a content slide with no action title",
                              where=where))
            continue
        shown = _shown_title(raw, spec)
        if em(shown) > title_max:
            blocking.append(t("{where}: the title is {width:g} wide (limit "
                              "{limit}); keep the judgment, cut the rest",
                              where=where, width=em(shown), limit=title_max))
        if shown.rstrip().endswith(("。", ".")):
            blocking.append(t("{where}: the title ends with a period; an "
                              "action title has none", where=where))
        low = shown.strip().lower()
        if low.endswith(LABEL_ENDINGS):
            blocking.append(t("{where}: the title '{title}' reads as a label; "
                              "say what the slide proves", where=where,
                              title=shown))
        lengths = _list_lengths(s)
        # An outline ledger has no figures to count (evidence.md §3)
        for n, word in ([] if spec.get("outline") else _count_words(shown)):
            if n not in lengths:
                blocking.append(t("{where}: the title counts {n} ('{word}') "
                                  "but no list on the slide has {n} items "
                                  "(found {found})", where=where, n=n,
                                  word=word, found=sorted(set(lengths)) or "-"))
        if points:
            rest = {k: v for k, v in s.items() if k not in ("title", "notes")}
            on_slide = set(evidence.slide_points(rest))
            for dp in evidence.DP_TOKEN_RE.findall(raw):
                if dp not in points or dp in on_slide:
                    continue
                inputs = set(evidence.calc_refs(str(points[dp].get("calc") or "")))
                leaves = set(evidence.leaf_inputs(dp, points))
                if not ((inputs and inputs <= on_slide) or
                        (leaves and leaves <= on_slide)):
                    blocking.append(t("{where}: the title's number "
                                      "{{{{dp:{id}}}}} is not shown on the "
                                      "slide nor calculated from numbers that "
                                      "are", where=where, id=dp))

    closers = [i for i in content if isinstance(slides[i], dict)
               and _has_so_what(slides[i])]
    if content and len(closers) > max(1, int(len(content) * SO_WHAT_SHARE)):
        advice.append(t("so_what closes {n} of {total} content slides (limit "
                        "{share:.0%}); let titles or sidebars carry the rest",
                        n=len(closers), total=len(content),
                        share=SO_WHAT_SHARE))
    run = 0
    for i in content:
        run = run + 1 if _has_so_what(slides[i]) else 0
        if run == 3:
            advice.append(t("{where}: the third so_what in a row; vary how "
                            "slides close",
                            where=evidence.slide_ref(slides[i], i)))

    if st.get("requireDecisionAudit") and \
            not isinstance(spec.get("decisionAudit"), dict):
        blocking.append(t("storyline.requireDecisionAudit is set but the spec "
                          "has no 'decisionAudit'"))
    if isinstance(spec.get("decisionAudit"), dict):
        blocking += _decision_findings(spec, appendix)
    return blocking, advice


def _decision_findings(spec: dict, appendix: set[int]) -> list[str]:
    da = spec["decisionAudit"]
    out: list[str] = []
    required = (
        ("constraints", t("every constraint and known cost, with the "
                          "headline recomputed")),
        ("alternative", t("the option a sceptic would propose, tested with "
                          "the same numbers")),
        ("failureThreshold", t("the input the answer is most sensitive to, "
                               "and where it breaks")),
        ("cases", t("the headline number in a base and a stress case")),
        ("gates", t("2–5 decision gates")),
    )
    for key, what in required:
        if not da.get(key):
            out.append(t("decisionAudit: no '{key}' ({what})", key=key,
                         what=what))
    cases = da.get("cases")
    if isinstance(cases, dict) and cases.get("holdsInStress") is False \
            and not da.get("closeTheGap"):
        out.append(t("decisionAudit.cases: the stress case does not hold — "
                     "say what the decision maker must approve to close the "
                     "gap ('closeTheGap')"))
    gates = da.get("gates")
    if isinstance(gates, list) and gates:
        if not GATES_MIN <= len(gates) <= GATES_MAX:
            out.append(t("decisionAudit.gates: {n} gates (give {lo}–{hi}: "
                         "metric, threshold, when, action)", n=len(gates),
                         lo=GATES_MIN, hi=GATES_MAX))
        for i, g in enumerate(gates):
            if not isinstance(g, dict):
                continue
            for key in ("metric", "threshold", "when", "action"):
                if g.get(key) in (None, ""):
                    out.append(t("decisionAudit.gates[{i}]: no '{key}'", i=i,
                                 key=key))
            idx = resolve(g.get("slide"), spec)
            if idx is None or idx in appendix:
                out.append(t("decisionAudit.gates[{i}]: the gate must sit on "
                             "a main-deck slide ('slide'), not in the "
                             "appendix", i=i))
    for i, f in enumerate(da.get("findings") or []):
        if not isinstance(f, dict):
            continue
        tri = f.get("triage")
        if tri not in TRIAGE:
            out.append(t("decisionAudit.findings[{i}]: triage '{got}' is not "
                         "one of {allowed}", i=i, got=tri,
                         allowed=list(TRIAGE)))
            continue
        targets = [resolve(r, spec) for r in _refs(f.get("slides"))]
        if tri == "body" and not any(x is not None for x in targets):
            out.append(t("decisionAudit.findings[{i}]: a 'body' finding names "
                         "the slide it changed ('slides')", i=i))
        if tri == "backup" and not any(x is not None for x in targets):
            out.append(t("decisionAudit.findings[{i}]: a 'backup' finding "
                         "names its appendix slide ('slides')", i=i))
        if tri == "drop" and not str(f.get("reason") or "").strip():
            out.append(t("decisionAudit.findings[{i}]: a 'drop' finding says "
                         "why ('reason')", i=i))
    return out


def audit(spec: dict) -> list[str]:
    blocking, advice = audit_split(spec)
    return blocking + advice
