#!/usr/bin/env python3
"""Text measurement shared by the drawing engine, the deck DSL, and the ledgers.

One definition, because three of them disagreeing would mean the auditor, the
author-time helpers, and the slot builders each drawing a different conclusion
about whether a string fits its box.
"""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

# Slides lays Japanese text out on a full-width grid: a CJK character occupies
# a whole cell and a Latin one about half. Widths are therefore counted in
# full-width equivalents ("em"), never in characters — len() is off by 2x on
# ASCII and says nothing useful about how much of a box a string takes.
_WIDE = "WFA"      # East_Asian_Width: Wide, Fullwidth, Ambiguous


@lru_cache(maxsize=8192)
def em(s: str) -> float:
    """Width of *s* in full-width equivalents.

    Memoised: the overlap audit measures the same labels many times over, and
    this is a per-character Unicode lookup.
    """
    return sum(1.0 if unicodedata.east_asian_width(c) in _WIDE else 0.5 for c in s)


# Advance widths of printable ASCII (U+0020-U+007E) in the bold faces titles
# are set in, as a fraction of the em, measured from the font files. CJK
# characters are a full em in both. Used where a few hundredths of an em
# decide whether a title wraps; everywhere else em()'s half-width model holds.
FACE_ASCII = {
    "Noto Sans JP": (
        0.227, 0.370, 0.574, 0.590, 0.590, 0.963, 0.740, 0.325, 0.378, 0.378, 0.507, 0.590,
        0.325, 0.370, 0.325, 0.387, 0.590, 0.590, 0.590, 0.590, 0.590, 0.590, 0.590, 0.590,
        0.590, 0.590, 0.325, 0.325, 0.590, 0.590, 0.590, 0.514, 1.007, 0.641, 0.681, 0.656,
        0.714, 0.615, 0.585, 0.717, 0.757, 0.330, 0.568, 0.686, 0.578, 0.853, 0.749, 0.770,
        0.667, 0.770, 0.682, 0.624, 0.625, 0.748, 0.619, 0.915, 0.627, 0.580, 0.613, 0.378,
        0.387, 0.378, 0.590, 0.567, 0.626, 0.591, 0.644, 0.527, 0.644, 0.581, 0.372, 0.597,
        0.640, 0.304, 0.306, 0.604, 0.315, 0.964, 0.641, 0.626, 0.644, 0.644, 0.437, 0.495,
        0.421, 0.637, 0.576, 0.863, 0.562, 0.574, 0.511, 0.378, 0.296, 0.378, 0.590,
    ),
    "M PLUS 1p": (
        0.304, 0.425, 0.478, 0.692, 0.625, 0.901, 0.753, 0.291, 0.426, 0.426, 0.536, 0.735,
        0.351, 0.471, 0.338, 0.546, 0.640, 0.640, 0.640, 0.640, 0.640, 0.640, 0.640, 0.640,
        0.640, 0.640, 0.418, 0.431, 0.681, 0.755, 0.681, 0.628, 0.818, 0.715, 0.620, 0.703,
        0.696, 0.601, 0.586, 0.756, 0.735, 0.351, 0.558, 0.678, 0.600, 0.878, 0.735, 0.798,
        0.628, 0.798, 0.651, 0.608, 0.668, 0.705, 0.715, 0.971, 0.678, 0.698, 0.651, 0.501,
        0.546, 0.501, 0.695, 0.609, 0.336, 0.576, 0.606, 0.540, 0.606, 0.570, 0.543, 0.601,
        0.605, 0.335, 0.378, 0.603, 0.335, 0.843, 0.600, 0.585, 0.601, 0.601, 0.485, 0.525,
        0.533, 0.590, 0.581, 0.831, 0.585, 0.585, 0.568, 0.535, 0.381, 0.535, 0.705,
    ),
}


def face_em(s: str, face: str | None = None) -> float:
    """Width of *s* in ems as set in *face* (bold). Faces not in FACE_ASCII,
    Arial among them, count as Noto Sans JP: Japanese text falls back to it."""
    table = FACE_ASCII.get(face or "") or FACE_ASCII["Noto Sans JP"]
    total = 0.0
    for c in s:
        o = ord(c)
        if 32 <= o < 127:
            total += table[o - 32]
        else:
            total += 1.0 if unicodedata.east_asian_width(c) in _WIDE else 0.5
    return total


def fit_em(text: str, budget: float, *, ellipsis: str = "…") -> str:
    """Truncate *text* to *budget* full-width equivalents, marking the cut.

    Room for the ellipsis is taken out of the budget, so the result is never
    wider than asked for.
    """
    if em(text) <= budget:
        return text
    mark = em(ellipsis)
    kept: list[str] = []
    used = 0.0
    for ch in text:
        if used + em(ch) > budget - mark:
            break
        kept.append(ch)
        used += em(ch)
    return "".join(kept).rstrip() + ellipsis


# ---------------------------------------------------------------------------
# Fitting text to its box
# ---------------------------------------------------------------------------
#
# The Slides API cannot switch a shape's "text fitting" option: `autofitType`
# accepts only NONE on write ("Autofit types other than NONE are not
# supported"), and inserting text resets it to NONE anyway. Text that runs
# past its box is therefore drawn outside it — spilling above and below a
# MIDDLE-anchored box, or upward from a BOTTOM-anchored one — which reads as
# the text being out of place. The fitting done in the editor has to be
# reproduced here, before the requests are sent.

# Slides' built-in left/right inner margin of a text frame (api-notes §14)
TEXT_INSET_X = 0.10
# Height of one line at lineSpacing 100, as a multiple of the font size. Measured
# on the live API (8-line text boxes read back from LARGE thumbnails): 1.19 for
# Noto Sans JP and Arial alike, at 12pt and 20pt, scaling linearly with
# lineSpacing (115% → 1.38, 120% → 1.44, 150% → 1.81). The 1.45 used before is
# the font's own ascent + descent, which Slides does not lay lines out by; it
# overestimated every block by about a fifth.
LINE_EM = 1.2
# A text block ends this far below whole lines (the top inset plus the first
# line's leading; measured 0.04–0.05in). It falls within the frame's bottom
# inset, so shrinking only requires whole lines to fit; growing a box adds it,
# so the grown frame holds the text with its inset.
FIT_INSET_Y = 0.05

FIT_MODES = ("shrink", "grow", "none")
DEFAULT_FIT = "shrink"
# How far fitting may go before it gives up and leaves the audit to report it
MIN_FIT_INSET = 0.03        # in, per side
MIN_FONT_RATIO = 0.7        # of the requested size
MIN_FONT_PT = 8.0
# A deck built for print (spec "density": "print" — a read-alone handout or
# a proposal read on paper) is read at arm's length, where 8, 9 and 10pt stay
# legible. Fitting there may go all the way down to this floor regardless of
# MIN_FONT_RATIO; a projected deck keeps the ratio.
PRINT_MIN_FONT_PT = 8.0
DENSITIES = ("print", "presentation")
FIT_STEP_PT = 0.5
FIT_STEP_INSET = 0.01
# Share of the column fitting counts as usable. Slides wraps a line that
# exactly fills its column: measured in a 2.6in box at 12pt (15.0 full-width
# characters by the formula), 14 fit and the 15th wraps — the same in a
# TEXT_BOX, RECTANGLE and ROUND_RECTANGLE, in Noto Sans JP and Arial. The
# audits keep the plain formula; fitting plans against this narrower column
# so what it declares fitted really does.
FIT_WIDTH = 0.95


def min_table_row_h(size: float) -> float:
    """The minimum height (in inches) a Slides table row actually takes.

    Setting `minRowHeight` below this value doesn't shrink the row. This is
    the text line height plus cell padding, calibrated to measurements (about
    0.35in at size 9, 0.335in at size 8, read off LARGE thumbnails of 12-row
    tables). Each further wrapped line adds about size × LINE_EM / 72 (a
    two-line 8pt row measured 0.47in).
    """
    return max(0.28, size * 1.45 / 72 + 0.175)


def wrapped_lines(text: str, width_in: float, size: float) -> int:
    """Lines *text* takes in a column *width_in* wide at *size* pt, for fitting.

    Counts against FIT_WIDTH of the column, so a line that would exactly fill
    it counts as wrapping, as it does in Slides.
    """
    per = max(width_in, 0.01) * FIT_WIDTH * 72.0 / size
    n = 0
    for ln in text.split("\n"):
        e = em(ln)
        n += max(1, int(e / per) + (1 if e % per else 0))
    return n


# Where a Japanese line may break without splitting a word: after a particle
# or punctuation, and before an opening bracket. A space next to a digit
# separates a number from its unit ("年 4,800 時間") and is not a break.
_PARTICLES = "をにはがでとのへも"
# Two-character particles: a break may follow them too ("文書検索から｜始める")
_PARTICLES2 = ("から", "まで", "より")
_CLOSERS = "、。，．）」』】"
_OPENERS = "（「『【"


def _is_cjk_content(ch: str) -> bool:
    """Kanji, katakana, or an alphanumeric: what can start a new phrase."""
    return ch.isascii() and ch.isalnum() or "\u30a0" <= ch <= "\u30ff" \
        or "\u3400" <= ch <= "\u9fff"


def _phrases(text: str) -> list[str]:
    """Split *text* into the pieces a line may break between."""
    out, cur = [], ""
    for i, ch in enumerate(text):
        nxt = text[i + 1] if i + 1 < len(text) else ""
        prev = text[i - 1] if i else ""
        if ch in _OPENERS and cur:
            out.append(cur)
            cur = ""
        cur += ch
        if not nxt or nxt in _CLOSERS:
            continue
        particle = ch in _PARTICLES or prev + ch in _PARTICLES2
        # "この" / "その" are not a phrase on their own: they stay with the
        # noun after them rather than end a line ("この｜問題は")
        if particle and len(cur) <= 2 and all(_is_hiragana(c) for c in cur):
            particle = False
        # A particle after a closing bracket stays with it: "）を" never
        # starts a line with "を"
        if (ch in _CLOSERS and nxt not in _PARTICLES) or (
                particle and _is_cjk_content(nxt)):
            out.append(cur)
            cur = ""
        elif ch == " " and not (prev.isdigit() or nxt.isdigit()) \
                and nxt not in _PARTICLES:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def wrap_phrases(text: str, width_in: float, size: float) -> str:
    """Insert line breaks so Japanese *text* wraps between phrases.

    Slides breaks Japanese at any character, so "4,800 時間" can end up with
    "間" alone on the next line, and the API has no word-break setting. Text
    that already fits, has its own line breaks, or has no Japanese comes back
    unchanged. A phrase wider than the column is left for Slides to break.
    """
    if "\n" in text or em(text) == len(text) * 0.5:
        return text
    per = max(width_in, 0.01) * FIT_WIDTH * 72.0 / size
    if em(text) <= per:
        return text
    return "\n".join(_balanced(_phrases(text), per))


def _is_hiragana(ch: str) -> bool:
    return "\u3041" <= ch <= "\u309f"


# How much a break inside a too-wide phrase costs, as a share of a fully
# empty line's raggedness: after a particle, middle dot or arrow it barely
# matters; between okurigana and the next kanji it can split a compound
# ("売り｜手"), so it is the last resort
_WEAK_BREAK = 0.1
_KANA_BREAK = 1.0


def _split_long(phrase: str) -> list[tuple[str, float]]:
    """Split a phrase too wide for its line, as (piece, cost of breaking
    after it). Pieces end after a particle, a middle dot or an arrow
    ("ペインポイントが｜あるかを", "政治・｜経済・"), or, at a higher cost, where
    hiragana gives way to kanji or katakana ("公開し｜影響コンシューマを") —
    never after an honorific prefix ("お客様")."""
    out, cur = [], ""
    for i, ch in enumerate(phrase):
        prev = phrase[i - 1] if i else ""
        after_mark = (prev in _PARTICLES or prev in "・→") and ch not in _CLOSERS
        kana_to_kanji = (_is_hiragana(prev) and prev not in "おご"
                         and not _is_hiragana(ch) and _is_cjk_content(ch)
                         and not ch.isascii())
        if cur and i and (after_mark or kana_to_kanji):
            out.append((cur, _WEAK_BREAK if after_mark else _KANA_BREAK))
            cur = ""
        cur += ch
    return out + ([(cur, 0.0)] if cur else [])


def _balanced(phrases: list[str], per: float) -> list[str]:
    """Lines joining *phrases*: as few as fit *per* em, then as even as
    possible, so no line is a lone word ("基準を｜定める", "この｜問題は…")."""
    pieces = [q for p in phrases
              for q in (_split_long(p) if em(p.strip()) > per else [(p, 0.0)])]
    phrases = [p for p, _ in pieces]
    cost = [c * per * per for _, c in pieces]
    n = len(phrases)

    def width(i: int, j: int) -> float:
        return em("".join(phrases[i:j]).strip())

    # best[i] = (lines, raggedness, break) for phrases[i:]. Raggedness is the
    # sum of each line's squared shortfall from the column, so a short line
    # anywhere — first or last — costs more than two half-full ones, plus
    # the cost of a weak break inside a too-wide phrase. A phrase wider than
    # the column takes a line of its own and is left for Slides
    best: list[tuple[int, float, int]] = [(0, 0.0, n)] * (n + 1)
    for i in range(n - 1, -1, -1):
        cand = []
        for j in range(i + 1, n + 1):
            w = width(i, j)
            if w > per and j > i + 1:
                break
            lines, ragged, _ = best[j]
            ragged += max(per - w, 0.0) ** 2 + (cost[j - 1] if j < n else 0.0)
            # on a tie, the longer first line reads more naturally
            cand.append((lines + 1, ragged, -j))
        lines, ragged, neg = min(cand)
        best[i] = (lines, ragged, -neg)
    out, i = [], 0
    while i < n:
        j = best[i][2]
        out.append("".join(phrases[i:j]).strip())
        i = j
    return out


def text_height(text: str, w: float, size: float, *, line_spacing: float = 100,
                inset: float = TEXT_INSET_X, line_em: float = LINE_EM) -> float:
    """Height in inches *text* needs in a box *w* wide with *inset* per side."""
    return (wrapped_lines(text, w - inset * 2, size) * size * line_em
            * (line_spacing / 100.0) / 72.0)


def min_font_size(size: float, floor: float | None = None) -> float:
    """The smallest size shrinking may reach from *size*.

    An explicit *floor* wins; otherwise 70% of the size, but never below 8pt,
    rounded up onto the 0.5pt grid shrinking steps along. A size already
    under the floor is left alone rather than grown.
    """
    if floor is None:
        floor = math.ceil(max(size * MIN_FONT_RATIO, MIN_FONT_PT) / FIT_STEP_PT) * FIT_STEP_PT
    return min(size, floor)


@dataclass(frozen=True)
class Fit:
    size: float
    inset: float
    fits: bool


def fit_box(need: Callable[[float, float], float], h: float, size: float,
            inset: float = TEXT_INSET_X, *, min_size: float | None = None,
            min_inset: float = MIN_FIT_INSET, slack: float = 0.0) -> Fit:
    """Pick the font size and inner margin that make text fit a box *h* tall.

    *need(size, inset)* returns the height in inches the text takes. Text that
    already fits comes back unchanged. Otherwise the margin is tightened
    first — it costs nothing visible — and the font shrinks in 0.5pt steps
    only once the margin alone is not enough. At each size the widest margin
    that fits is kept. When even the smallest size and margin do not fit,
    those are returned with ``fits=False``: the best that can be done, and
    the caller's audit still reports it.
    """
    if need(size, inset) <= h + slack:
        return Fit(size, inset, True)
    floor_inset = min(min_inset, inset)
    insets = []
    i = inset
    while i > floor_inset + 1e-9:
        insets.append(round(i, 4))
        i -= FIT_STEP_INSET
    insets.append(floor_inset)

    lo = min_font_size(size, min_size)
    sizes = [size]
    s = math.floor(size / FIT_STEP_PT - 1e-6) * FIT_STEP_PT
    while s > lo + 1e-9:
        sizes.append(s)
        s -= FIT_STEP_PT
    if lo < size:
        sizes.append(lo)

    for s in sizes:
        for i in insets:
            if need(s, i) <= h + slack:
                return Fit(s, i, True)
    return Fit(sizes[-1], floor_inset, False)


def grow_box(y: float, h: float, need: float, valign: str) -> tuple[float, float]:
    """Grow a box to *need* tall, keeping the edge its text is anchored to.

    Reproduces "resize shape to fit text": a TOP-anchored box grows down, a
    BOTTOM-anchored one up, a MIDDLE one both ways. A box is never shrunk.
    """
    if need <= h:
        return y, h
    extra = need - h
    if valign == "MIDDLE":
        y -= extra / 2
    elif valign in ("BOTTOM", "END"):
        y -= extra
    return y, need


def describe_fit(size: float, inset: float, fit: Fit) -> str:
    """What fitting changed, e.g. "14→11.5pt, inset 0.10→0.04in" ("" if nothing)."""
    parts = []
    if fit.size != size:
        parts.append(f"{size:g}→{fit.size:g}pt")
    if abs(fit.inset - inset) > 1e-9:
        parts.append(f"inset {inset:.2f}→{fit.inset:.2f}in")
    return ", ".join(parts)
