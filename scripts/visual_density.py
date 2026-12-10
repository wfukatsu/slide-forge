#!/usr/bin/env python3
"""Visual-density audit for a deck spec: does the deck show, or only tell?

A deck can pass every geometry check and still be a document in slide form:
a lead-in line, a table and an implication box on page after page. A new deck
is **visual-first by default**: every content page carries a picture, and
`build_deck.py --strict` fails on these findings
(``references/slide-patterns.md`` "Show before you tell"):

- a content page with no picture — no diagram, chart, illustration, image or
  pictogram cards. A comparison table (COMPARISON_TABLE_COLS or more columns)
  counts: comparing values across attributes is what a table is for. A
  deliberate text page says why in ``"textOnly": "<reason>"``, which also
  spares it the table rule below, never the word limit;
- a page carrying more words than its density allows (CHAR_LIMIT, measured
  with ``_text.em``: a CJK character is 1, an ASCII character 0.5);
- a two-column "item / description" table — parallel items that read better
  as pictogram cards (``cards`` + ``icons``), ``icon_grid`` or ``icon_row``.

A read-alone deck (``"density": "print"``) differs in two places, from
the consulting decks it is modelled on (references/consulting-format.md):
its summary pages -- a page marked ``"summary": true``, or a ``textOnly``
page -- run to SUMMARY_LIMIT, because an executive summary there is a
page of bold conclusions and sub-bullets; and a "Key insights" panel
beside the chart is the norm, so the so_what advice below is not given.

Advice only, never failing: implication boxes (``so_what``) on more than
KICKER_SHARE of content pages of a deck that is presented. A spec with ``"visualFirst": false`` (a deck
the user asked to be text) gets all of it as advice, and so does a page
replaced in an existing deck (``--into``), whose layout was already approved.

Speaker notes are not counted: they are where the detail is meant to go.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
from _text import em  # noqa: E402
from reading_level import _figure_strings, _lines, _plain  # noqa: E402

# Visible words per content page, by spec "density". A deck without one is
# held to the middle: most decks without a stated density are talks.
CHAR_LIMIT = {"presentation": 150, "print": 320, None: 220}
# A read-alone summary page (executive summary, one-page brief): bold
# conclusions with sub-bullets at 9-10pt. The consulting decks studied ran
# 1,500-1,800 characters on these pages
SUMMARY_LIMIT = {"print": 1800}
KICKER_SHARE = 0.2
DESC_TABLE_MIN_ROWS = 3
DESC_CELL_EM = 12
# Above this many pages, one kind of finding is summed up on one line
MAX_LISTED = 5
# A table this wide compares values across attributes: it carries the page
COMPARISON_TABLE_COLS = 3

# Figures that are words in a box, not a picture. A `cards` figure with
# pictograms (`icons`) counts as a picture.
TEXT_FIGURES = frozenset({
    "lead_in", "so_what", "source_note", "governing_message", "cards",
    "table", "exec_summary", "ghost", "band", "exhibit_frame", "storyline",
    "label", "text", "banner", "kv_rows", "checklist", "data_needed",
    # Page furniture and call-outs of the consulting format: they annotate
    # a picture, they are not one
    "tracker", "sticker", "chart_header", "badge", "box",
})
# Marks that carry no words and are no picture either
NON_PICTURE = frozenset({"rule", "delta_arrow"})
# Furniture read as a label, not prose: not counted toward the word limit
_FURNITURE = frozenset({"source_note", "tracker", "sticker"})
# Figures that are the deck's own map (summary, storyline, skeleton): a page
# carrying one frames the deck, like a section divider, and is not counted
DECK_MAP_FIGURES = frozenset({"exec_summary", "storyline", "ghost"})
# Layout names that frame the deck rather than carry content
_STRUCTURAL = ("COVER", "SECTION", "CLOSING", "TITLE_SLIDE", "AGENDA")

register({
    "{where}: no picture on this content page; draw its content's shape — "
    "flow, chart, diagram, illustration, pictogram cards — or say why it is "
    "text in \"textOnly\"":
        "{where}: この本文ページに図がありません。中身の形を図にしてください"
        "（フロー・グラフ・図解・イラスト・アイコン付きカードなど）。文字だけに"
        "する理由があれば \"textOnly\" に書いてください",
    "{n} content pages have no picture (pages {pages}); draw each page's "
    "shape, or say why it is text in \"textOnly\"":
        "本文 {n} ページに図がありません（{pages} ページ）。各ページの中身の形を"
        "図にするか、文字だけにする理由を \"textOnly\" に書いてください",
    "{where}: \"textOnly\" needs the reason this page is text":
        "{where}: \"textOnly\" には、このページを文字だけにする理由を書いてください",
    "unset": "density 未指定",
    "{where}: {width:g} characters of text on one page (limit {limit} for "
    "{density}); move detail to the notes, or let a figure carry it":
        "{where}: 1 ページに全角 {width:g} 文字分の文字があります（{density} の"
        "目安は {limit}）。詳細はノートへ移すか、図に語らせてください",
    "{n} pages carry more than {limit} characters of text ({density}): pages "
    "{pages}; move detail to the notes, or let a figure carry it":
        "{n} ページで文字が {density} の目安（全角 {limit} 文字）を超えています"
        "（{pages} ページ）。詳細はノートへ移すか、図に語らせてください",
    "two-column 'item / description' tables on {n} pages (pages {pages}); "
    "parallel items read better as cards with icons, icon_grid or icon_row":
        "「項目・説明」の 2 列の表が {n} ページにあります（{pages} ページ）。"
        "並列の項目は icons 付きの cards・icon_grid・icon_row のほうが伝わります",
    "{where}: a two-column 'item / description' table with {n} rows; "
    "parallel items read better as cards with icons, icon_grid or icon_row":
        "{where}: 「項目・説明」の 2 列の表が {n} 行あります。並列の項目は "
        "icons 付きの cards・icon_grid・icon_row のほうが伝わります",
    "implication boxes (so_what) on {n} of {total} content pages (guideline "
    "≤ {share:.0%}); keep them for implications the figure does not show":
        "結論の囲み（so_what）が本文 {total} ページ中 {n} ページにあります"
        "（目安は {share:.0%} 以下）。図から読み取れない示唆だけに使ってください",
})


def _density_name(density) -> str:
    return density if density in ("presentation", "print") else t("unset")


def is_structural(slide: dict) -> bool:
    layout = str(slide.get("layout", "")).upper()
    if any(k in layout for k in _STRUCTURAL):
        return True
    return any(isinstance(f, dict) and f.get("type") in DECK_MAP_FIGURES
               for f in slide.get("figures") or [])


def _kind(fig: dict) -> str:
    return str(fig.get("type") or "")


def is_picture(fig: dict) -> bool:
    kind = _kind(fig)
    if kind == "cards":
        return any(fig.get("icons") or [])
    return bool(kind) and kind not in TEXT_FIGURES and kind not in NON_PICTURE


def page_width(slide: dict) -> float:
    """Prose on a page (title, body, text figures), in full-width character
    equivalents."""
    total = 0.0
    for key in ("title", "subtitle"):
        if isinstance(slide.get(key), str):
            total += em(_plain(slide[key]).replace("\n", ""))
    bodies = slide.get("bodies")
    if bodies is None and slide.get("body") is not None:
        bodies = [slide["body"]]
    for body in bodies or []:
        total += sum(em(_plain(ln).strip()) for ln in _lines(body))
    # Labels inside a picture (axis ticks, calendar days, code) are part of
    # the picture, not prose to read
    # A source note is reference matter, not prose to read: counting it would
    # make the best-sourced page the wordiest
    for fig in slide.get("figures") or []:
        if isinstance(fig, dict) and _kind(fig) in TEXT_FIGURES \
                and _kind(fig) not in _FURNITURE:
            total += sum(em(_plain(s).replace("\n", ""))
                         for s in _figure_strings(fig))
    return total


def _desc_table_rows(fig: dict) -> int:
    """Rows of a two-column table whose second column is prose, else 0."""
    if _kind(fig) != "table":
        return 0
    rows = [r for r in (fig.get("rows") or []) if isinstance(r, (list, tuple))]
    headers = fig.get("headers") or []
    if len(rows) < DESC_TABLE_MIN_ROWS:
        return 0
    if any(len(r) != 2 for r in rows) or (headers and len(headers) != 2):
        return 0
    # A numbered first column is an ordered list, not parallel items
    if all(str(r[0]).strip().rstrip(".").isdigit() for r in rows):
        return 0
    desc = [em(_plain(str(r[1]))) for r in rows]
    return len(rows) if sum(desc) / len(desc) >= DESC_CELL_EM else 0


def _pages(nums: list[int], show: int = 12) -> str:
    out = ", ".join(str(n) for n in nums[:show])
    return out + (", …" if len(nums) > show else "")


def is_comparison_table(fig: dict) -> bool:
    """A table that compares values across attributes (3+ columns)."""
    if _kind(fig) != "table":
        return False
    rows = [r for r in (fig.get("rows") or []) if isinstance(r, (list, tuple))]
    width = len(fig.get("headers") or (rows[0] if rows else []))
    return width >= COMPARISON_TABLE_COLS and len(rows) >= 2


def carries_picture(figs: list[dict]) -> bool:
    return any(is_picture(f) or is_comparison_table(f) for f in figs)


def visual_first(spec: dict) -> bool:
    """Whether the findings that make a deck text-heavy fail the build."""
    return spec.get("visualFirst", True) is not False


def audit_split(spec: dict) -> tuple[list[str], list[str]]:
    """(blocking, advice): what makes the deck text-heavy, and what is only
    advice. Both lists are empty when the deck shows as well as tells."""
    blocking: list[str] = []
    advice: list[str] = []
    density = spec.get("density")
    limit = CHAR_LIMIT.get(density, CHAR_LIMIT[None])
    # A format can set its own cap: the consulting page is set at 9pt, not
    # print's ~11pt, so the same area reads (11/9)^2 ~ 1.5x the words
    if isinstance(spec.get("charLimit"), (int, float)):
        limit = spec["charLimit"]
    content = 0
    kickers = 0
    bare: list[tuple[int, str]] = []
    wordy: list[tuple[int, str]] = []
    tables: list[tuple[int, str]] = []

    for i, s in enumerate(spec.get("slides", [])):
        if not isinstance(s, dict) or is_structural(s) or s.get("$template"):
            continue
        where = f"slides[{i}] ({s.get('title') or s.get('layout')})"
        # Page furniture the template adds ("$chrome") is no content
        figs = [f for f in (s.get("figures") or [])
                if isinstance(f, dict) and not f.get("$chrome")]
        if not figs and not s.get("body") and not s.get("bodies"):
            continue
        content += 1
        if any(_kind(f) == "so_what" for f in figs):
            kickers += 1
        width = page_width(s)
        page_limit = limit
        if density in SUMMARY_LIMIT and (s.get("summary") or
                                         s.get("textOnly") is not None):
            page_limit = SUMMARY_LIMIT[density]
        if width > page_limit:
            wordy.append((i + 1, t(
                "{where}: {width:g} characters of text on one page (limit "
                "{limit} for {density}); move detail to the notes, or let a "
                "figure carry it", where=where, width=round(width),
                limit=page_limit, density=_density_name(density))))
        reason = s.get("textOnly")
        # A deliberate text page (a definition, a sample of a text part) is
        # spared the picture and table rules, never the word limit
        for f in (figs if reason is None else []):
            n = _desc_table_rows(f)
            if n:
                tables.append((i + 1, t(
                    "{where}: a two-column 'item / description' table with "
                    "{n} rows; parallel items read better as cards with "
                    "icons, icon_grid or icon_row", where=where, n=n)))
        if reason is not None:
            if not (isinstance(reason, str) and reason.strip()):
                blocking.append(t(
                    "{where}: \"textOnly\" needs the reason this page is "
                    "text", where=where))
        elif not carries_picture(figs):
            bare.append((i + 1, t(
                "{where}: no picture on this content page; draw its "
                "content's shape — flow, chart, diagram, illustration, "
                "pictogram cards — or say why it is text in \"textOnly\"",
                where=where)))

    if len(bare) > MAX_LISTED:
        blocking.append(t(
            "{n} content pages have no picture (pages {pages}); draw each "
            "page's shape, or say why it is text in \"textOnly\"",
            n=len(bare), pages=_pages([p for p, _ in bare])))
    else:
        blocking += [m for _, m in bare]
    if len(wordy) > MAX_LISTED:
        blocking.append(t(
            "{n} pages carry more than {limit} characters of text ({density}): "
            "pages {pages}; move detail to the notes, or let a figure carry it",
            n=len(wordy), limit=limit, density=_density_name(density),
            pages=_pages([p for p, _ in wordy])))
    else:
        blocking += [m for _, m in wordy]
    pages = sorted({p for p, _ in tables})
    if len(tables) > MAX_LISTED:
        blocking.append(t(
            "two-column 'item / description' tables on {n} pages (pages "
            "{pages}); parallel items read better as cards with icons, "
            "icon_grid or icon_row", n=len(pages), pages=_pages(pages)))
    else:
        blocking += [m for _, m in tables]
    if density != "print" and content >= 5 and kickers / content > KICKER_SHARE:
        advice.append(t(
            "implication boxes (so_what) on {n} of {total} content pages "
            "(guideline ≤ {share:.0%}); keep them for implications the "
            "figure does not show", n=kickers, total=content,
            share=KICKER_SHARE))
    if not visual_first(spec):
        return [], blocking + advice
    return blocking, advice


def audit(spec: dict) -> list[str]:
    """Every finding, blocking first; an empty list when the deck shows as
    well as tells."""
    blocking, advice = audit_split(spec)
    return blocking + advice
