#!/usr/bin/env python3
"""Primitives for drawing diagrams on a slide.

Used together with `TemplateDeck` from `build_deck.py`. Draws diagrams that
placeholders alone can't express (comparison diagrams, flows, architecture,
bar charts, etc.), using the template's color scheme.

    import sys; sys.path.insert(0, "<skill>/scripts")
    import importlib.util
    spec = importlib.util.spec_from_file_location("bd", "<skill>/scripts/build_deck.py")
    bd = importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
    from diagrams import Canvas

    deck = bd.TemplateDeck.create(template, title="…")
    ref = deck.add_slide("TITLE_ONLY", title="…")
    d = Canvas(deck, ref["slideId"], template)
    d.box(0.5, 1.2, 2.6, 0.9, "Inner Loop", fill=d.P.primary, color="#FFFFFF")
    d.arrow(3.2, 1.65, 4.0, 1.65)

All coordinates are in inches. The origin is the top-left of the slide.

When connecting shapes to each other, don't write the coordinates by hand —
use one of the following instead. The Slides API doesn't error out even if
endpoints are misaligned, so hand-written coordinates are a common source of
mistakes.

    a = d.shape(1.0, 1.0, 1.6, 0.6, text="A")   # shape() returns an objectId
    b = d.shape(4.0, 2.0, 1.6, 0.6, text="B")
    d.connect(a, b)              # API connector. Bound to the shapes; follows them when moved
    d.link(a, b)                 # a line between centers, endpoints at the edge intersections
    d.line(..., free=True)       # axes, leader lines, etc. — lines that correctly don't touch anything

    for msg in d.audit_connectors():   # catch floating/buried lines at the coordinate stage
        print(msg)

This module is for diagrams that accurately represent structure. "Illustrative
diagrams" that depict a concept visually are handled by `illustrations`
(drawn with shapes), `icons` (brand icon assets), and `images` (AI-generated
or supplied images). All are exposed as Canvas methods.

    d.icon_flow(0.7, 1.2, 8.6, [("person", "利用者"), ("server", "API")])
    d.asset_icon_flow(0.7, 2.4, 8.6, [("job-seeker", "求職者"), ("interview", "面接")])
    d.pyramid(1.6, 2.4, 6.8, 2.4, ["経営指標", "業務指標", "システム指標"])
    d.image(0.6, 1.1, 4.2, 2.6, "assets/photo.png", fit="contain")
    d.ai_image(5.2, 1.1, 4.2, 2.6, "夜間に自動でビルドが回っている様子")
"""
from __future__ import annotations

import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _auth  # noqa: E402
from _i18n import t, register  # noqa: E402
from _text import (  # noqa: E402
    DEFAULT_FIT, FIT_INSET_Y, FIT_MODES, LINE_EM as _LINE_EM, describe_fit, em,
    TEXT_INSET_X, fit_box, grow_box, text_height, wrap_phrases, wrapped_lines)
# Color utilities were moved to colors.py. Re-exported from here so existing
# imports like `from diagrams import lighten` keep working.
from colors import (  # noqa: E402,F401
    Palette, contrast_ratio, darken, lighten, mix, readable_on, relative_luminance,
)
from charts import ChartMixin  # noqa: E402
from cloud_icons import CloudIconMixin  # noqa: E402
from icons import IconLibraryMixin  # noqa: E402
from illustrations import IllustrationMixin  # noqa: E402
from images import ImageMixin  # noqa: E402
from patterns import PatternMixin  # noqa: E402
from pages import PageMixin  # noqa: E402
from events import EventMixin  # noqa: E402
from calendars import CalendarMixin  # noqa: E402
from consulting import ConsultingMixin  # noqa: E402
from sheets_link import SheetsChartMixin  # noqa: E402

register({
    "A word is wider than its box and will break inside it ({per:.1f} "
    "characters per line): \"{text}\"":
        "単語が枠より広く、途中で折り返されます（1 行 {per:.1f} 文字）: \"{text}\"",
    "cards: icons has {got} entries for {n} cards":
        "cards: カード {n} 枚に対して icons が {got} 個あります",
    "unknown text_fit '{mode}' (use one of: {modes})":
        "未知の text_fit '{mode}' です（{modes} のいずれか）",
    "Box grown to fit its text (height {h0:.2f}→{h1:.2f}in): \"{text}\"":
        "テキストに合わせて枠を広げました（高さ {h0:.2f}→{h1:.2f}in）: 「{text}」",
    "Text fitted to its box ({detail}): \"{text}\"":
        "テキストを枠に合わせました（{detail}）: 「{text}」",
    "  warn: text inside a shape rotated {rotation} degrees will rotate with it "
    "(\"{head}\"). Draw the shape without text and overlay a label()":
        "  warn: 回転 {rotation}度 の図形に文字を入れています。"
        "文字も回ります（「{head}」）。"
        "図形は text 無しで描き、label() を重ねてください",
    "  warn: code_block contains characters outside the BMP (emoji etc.). "
    "Slides API text ranges are in UTF-16 units, so highlight ranges may shift":
        "  warn: code_block に BMP 外の文字（絵文字等）が含まれています。"
        "Slides API の文字範囲は UTF-16 単位のため、ハイライトの色範囲が"
        "ずれる可能性があります",
    "Shape has no recorded geometry: {id}": "座標が分からない図形です: {id}",
    "connect() can only join shapes drawn by this Canvas":
        "connect() は Canvas が描いた図形どうしにのみ使えます",
    "vlink: x={x:.2f} misses a box spanning {a:.2f}-{b:.2f}; "
    "the boxes do not overlap horizontally — use elbow() or link()":
        "vlink: x={x:.2f} が {a:.2f}〜{b:.2f} の箱から外れています。"
        "箱が左右に重なっていないので elbow() か link() を使ってください",
    "hlink: y={y:.2f} misses a box spanning {a:.2f}-{b:.2f}; "
    "the boxes do not overlap vertically — use elbow() or link()":
        "hlink: y={y:.2f} が {a:.2f}〜{b:.2f} の箱から外れています。"
        "箱が上下に重なっていないので elbow() か link() を使ってください",
    "node: pass only one of icon / cloud_icon / asset_icon":
        "node: icon / cloud_icon / asset_icon はどれか 1 つだけ指定してください",
    "start point": "始点",
    "end point": "終点",
    "The {endpoint} of a connector does not touch any shape "
    "(nearest shape is {near:.2f}in away)":
        "コネクタの{endpoint}がどの図形にも接していません"
        "（最寄りの図形まで {near:.2f}in）",
    "The {endpoint} of an anchored arrow is {gap:.2f}in "
    "off the nearest shape edge; join boxes with "
    "vlink() / hlink() / link() instead of typed coordinates":
        "矢印の{endpoint}が最寄りの図形の辺から {gap:.2f}in ずれています。"
        "座標の手打ちではなく vlink() / hlink() / link() で箱どうしをつないでください",
    "The {endpoint} of a connector is buried inside a shape ({depth:.2f}in deep)":
        "コネクタの{endpoint}が図形の内部に埋まっています（{depth:.2f}in 食い込み）",
    "Text is hidden behind a shape drawn later ({area:.3f}in²): "
    "\"{text}\" is covered by \"{cover}\"":
        "文字が後から描いた図形に隠れています（{area:.3f}in²）:"
        "「{text}」を「{cover}」が覆っている",
    "Text sits on a table that runs into it ({area:.3f}in²): \"{text}\"":
        "表が伸びて文字に重なっています（{area:.3f}in²）: 「{text}」",
    "Text labels collide ({area:.3f}in²): \"{a}\" and \"{b}\"":
        "文字どうしがぶつかっています（{area:.3f}in²）:「{a}」と「{b}」",
    "A line runs across text ({length:.2f}in inside): \"{text}\"":
        "線が文字の上を走っています（{length:.2f}in 分）:「{text}」",
    "{v:.2f}in past the left edge": "左に {v:.2f}in",
    "{v:.2f}in past the top edge": "上に {v:.2f}in",
    "{v:.2f}in past the right edge": "右に {v:.2f}in",
    "{v:.2f}in past the bottom edge": "下に {v:.2f}in",
    "A shape extends beyond the slide ({over}): \"{name}\"":
        "図形がスライドの外に出ています（{over}）:「{name}」",
    "A line endpoint is outside the slide: ({x:.2f}, {y:.2f})":
        "線の端点がスライドの外にあります: ({x:.2f}, {y:.2f})",
    "Too much text for the box (needs {need:.2f}in > box {h:.2f}in / {lines} lines): "
    "\"{text}\"":
        "枠に対して文字が多すぎます"
        "（必要 {need:.2f}in > 枠 {h:.2f}in / {lines}行）:「{text}」",
    "The wrapped last line keeps only {tail:.1f} characters ({per:.1f} per line): "
    "\"{text}\"":
        "折り返しの最終行に文字が {tail:.1f} 字しか残りません"
        "（1行 {per:.1f} 字）:「{text}」",
    "link() can only join shapes with known geometry":
        "link() は座標の分かる図形どうしにのみ使えます",
    "hbars: rows is empty": "hbars: rows が空です",
})


# ---------- Drawing ----------

# Random token to avoid object ID collisions across processes
import uuid  # noqa: E402
_RUN_TOKEN = uuid.uuid4().hex[:4]

# Default values immediately after createShape (confirmed empirically). Lets us
# skip sending updateShapeProperties / updateParagraphStyle calls that would
# just set the same values. batchUpdate's duration is roughly proportional to
# the number of requests, so this omission directly shortens generation time
# (about 19% saved on a real deck).
#
#   Other than TEXT_BOX ... fill/outline come from the theme (not NOT_RENDERED),
#                            contentAlignment=MIDDLE, paragraph alignment=CENTER
#   TEXT_BOX     ... both fill and outline are NOT_RENDERED, contentAlignment=TOP,
#                    paragraph alignment=START
_DEFAULT_VALIGN = {"TEXT_BOX": "TOP"}
_DEFAULT_ALIGN = {"TEXT_BOX": "START"}


def _default_align(kind: str) -> str:
    return _DEFAULT_ALIGN.get(kind, "CENTER")


# Slides derives a rounded rectangle's corner radius from the shape itself --
# one sixth of the shorter side -- rather than from a fixed length. The same
# "rounded box" therefore reads as a crisp chip at 0.3in tall and as a blob at
# 2in. Past MAX_ROUND_SIDE the corner is squared off, so a large panel keeps a
# tight edge instead of growing rounder as it grows bigger.
MAX_ROUND_SIDE = 0.60  # in; holds the drawn radius at or under 0.10in
_SQUARED_OFF = {
    "ROUND_RECTANGLE": "RECTANGLE",
    "ROUND_1_RECTANGLE": "RECTANGLE",
    "ROUND_2_SAME_RECTANGLE": "RECTANGLE",
    "ROUND_2_DIAGONAL_RECTANGLE": "RECTANGLE",
}


DEFAULT_LABEL_LANG = "ja"


def _corner_safe(kind: str, w: float, h: float) -> str:
    """Square off a rounded rectangle too big to stay subtly rounded."""
    if min(w, h) <= MAX_ROUND_SIDE:
        return kind
    return _SQUARED_OFF.get(kind, kind)



def _ends(anchored) -> tuple[bool, bool]:
    """Normalise _anchored (bool or a (start, end) pair) to a pair."""
    if isinstance(anchored, (tuple, list)):
        return bool(anchored[0]), bool(anchored[1])
    return bool(anchored), bool(anchored)


# A line exactly as wide as its column fits: floating-point error and the
# em model's own rounding (well under a point) must not count it as wrapping
# onto an all-but-empty second line
_EM_EPS = 0.05


def _line_count(e: float, per: float) -> int:
    """Lines a line *e* em wide takes in a column of *per* em."""
    full, tail = divmod(e, per)
    return max(1, int(full) + (1 if tail > _EM_EPS else 0))

def _widest_word(text: str, em) -> str:
    """The widest run of text Slides will not break: a space-free run of
    ASCII (a number, a unit, a word). CJK breaks between any two
    characters, so it never forms such a run."""
    best, best_w = "", 0.0
    for ln in str(text).split("\n"):
        run = []
        for ch in ln + " ":
            if ch.isascii() and not ch.isspace():
                run.append(ch)
                continue
            if run:
                word = "".join(run)
                w_ = em(word)
                if w_ > best_w:
                    best, best_w = word, w_
                run = []
    return best


class Canvas(IllustrationMixin, IconLibraryMixin, CloudIconMixin, ImageMixin,
             ChartMixin, PatternMixin, PageMixin, EventMixin, CalendarMixin,
             ConsultingMixin, SheetsChartMixin):
    """Thin wrapper for drawing shapes on a single slide."""

    _seq = 0

    # Connector connection sites (4 points, common to all shapes)
    SITE_TOP, SITE_LEFT, SITE_BOTTOM, SITE_RIGHT = 0, 1, 2, 3

    def __init__(self, deck, slide_id: str, template: dict):
        self.deck = deck
        self.slide_id = slide_id
        # The language of the furniture this canvas prints around the caller's
        # content — table headers, axis ends, "Source:". Taken from the deck so
        # one spec sets it once; see _label().
        self.lang = getattr(deck, "lang", None) or DEFAULT_LABEL_LANG
        import design_system
        template = design_system.compile_template(template)
        self._template_colors = template.get("colors", {})
        # The template's optional "style" block: how charts are painted and
        # labelled (references/consulting-format.md). Absent, every part
        # keeps its long-standing look.
        self.style = dict(template.get("style") or {})
        self.P = Palette(self._template_colors, self.style)
        page = template.get("pageSize", {})
        self.page_w = page.get("widthInches", 10.0)
        self.page_h = page.get("heightInches", 5.625)
        # Actual coordinates of drawn shapes. Kept so connector endpoints can be
        # determined automatically.
        self.rects: dict[str, tuple] = {}
        # Record of drawn lines. Used by the audit to catch connectors whose
        # endpoints don't touch anything.
        self.connectors: list[dict] = []
        # Record of shapes that have text. Used to audit overlaps and text overflow.
        self.texts: dict[str, dict] = {}
        # Record of filled shapes. If drawn later, they can cover text underneath.
        self.solids: list[dict] = []
        # Inner margin (inches) for text drawn on this canvas. None keeps the
        # inset Slides bakes in; a smaller value tightens it to fit more text
        # in the same box. See _text_inset() / shape().
        self.text_margin: float | None = None
        # What to do with text that runs past its box: "shrink" (tighten the
        # margin, then the font), "grow" (heighten the box), or "none". The
        # API cannot turn on Slides' own fitting, so it is done here. None
        # means DEFAULT_FIT. See _fit_text().
        self.text_fit: str | None = None
        # The smallest font size shrinking may reach, in pt. None derives it
        # from each shape's own size (see _text.min_font_size).
        self.min_font_size: float | None = None
        # One line per shape whose text was fitted, for the build to report
        self.fit_notes: list[str] = []
        # Every page element this canvas creates, in creation order, as
        # (objectId, kind). draw_figures() takes the slice one figure created
        # and groups it, so a composite figure moves as one object in the
        # editor. Tables and images are recorded too, but never grouped:
        # the API refuses tables, and an image's frame-fill transform is
        # applied after creation (see Deck._post_pass)
        self.elements: list[tuple[str, str]] = []
        self._seq = 0

    def _label(self, key: str, override=None) -> str:
        """A word this canvas prints itself: the caller's, else the resource.

        These primitives used to hard-code Japanese defaults, so an English
        deck came out with Japanese furniture around English content. The
        resource lives in slide-templates/i18n/ alongside the template labels,
        so both sides of a slide speak one language.
        """
        if override is not None:
            return override
        from slide_templates import resolve_label
        return resolve_label(key, self.lang)

    def default_font(self) -> str:
        """The face for text a part draws without naming one.

        A template's "style.fonts" maps a label language to a face, so an
        English consulting deck sets in Arial while a Japanese one keeps a
        face that has Japanese glyphs (Arial has none, and Slides would
        substitute one of its own). Without the block, Noto Sans JP.
        """
        fonts = self.style.get("fonts") or {}
        return fonts.get(self.lang) or fonts.get("default") or "Noto Sans JP"

    def mono_font(self) -> str:
        """The face for code: the design system's font.mono, else Roboto Mono."""
        return self.style.get("monoFont") or "Roboto Mono"

    def style_flag(self, key: str, default=None):
        """A value from the template's "style" block (None when unset)."""
        return self.style.get(key, default)

    def _oid(self, prefix: str) -> str:
        Canvas._seq += 1
        # _RUN_TOKEN is a per-process random value. With a plain sequence number
        # alone, a second drawing pass from a different process onto an existing
        # deck would renumber starting from dg*0001 and collide.
        return f"dg{_RUN_TOKEN}{prefix}{Canvas._seq:04d}"

    def _elem_props(self, x, y, w, h, rotation: float = 0.0,
                    flip_x: bool = False, flip_y: bool = False):
        """Element position and size. rotation is in degrees; rotates in place around the center.

        The Slides API has no rotation-angle field, so it's expressed as an affine transform.
            x' = scaleX·x + shearX·y + translateX
            y' = shearY·x + scaleY·y + translateY

        flip_x / flip_y produce a mirror image (negative scale). Needed for
        left-right asymmetric shapes like RIGHT_TRIANGLE, so a right triangle
        facing any of the 4 corners can be made. Not combined with rotation.
        """
        if (flip_x or flip_y) and not rotation:
            transform = {
                "scaleX": -1 if flip_x else 1,
                "scaleY": -1 if flip_y else 1,
                "translateX": _auth.inches(x + (w if flip_x else 0)),
                "translateY": _auth.inches(y + (h if flip_y else 0)),
                "unit": "EMU",
            }
        elif rotation:
            th = math.radians(rotation)
            cos, sin = math.cos(th), math.sin(th)
            cx, cy = x + w / 2, y + h / 2
            transform = {
                "scaleX": cos, "scaleY": cos, "shearX": -sin, "shearY": sin,
                "translateX": _auth.inches(cx - (cos * (w / 2) - sin * (h / 2))),
                "translateY": _auth.inches(cy - (sin * (w / 2) + cos * (h / 2))),
                "unit": "EMU",
            }
        else:
            transform = {
                "scaleX": 1, "scaleY": 1,
                "translateX": _auth.inches(x), "translateY": _auth.inches(y),
                "unit": "EMU",
            }
        return {
            "pageObjectId": self.slide_id,
            "size": {
                "width": {"magnitude": _auth.inches(w), "unit": "EMU"},
                "height": {"magnitude": _auth.inches(h), "unit": "EMU"},
            },
            "transform": transform,
        }

    @staticmethod
    def _aabb(x, y, w, h, rotation: float = 0.0):
        """Bounding box after rotation. Use this for hit testing and audits."""
        if not rotation:
            return (x, y, w, h)
        th = math.radians(rotation)
        cos, sin = abs(math.cos(th)), abs(math.sin(th))
        nw, nh = w * cos + h * sin, w * sin + h * cos
        return (x + (w - nw) / 2, y + (h - nh) / 2, nw, nh)

    def _solid(self, hex_color, alpha: float = 1.0):
        return {"solidFill": {"color": {"rgbColor": _auth.hex_to_rgb(hex_color)},
                              "alpha": alpha}}

    # ---- Shapes ----

    def shape(self, x, y, w, h, *, kind="RECTANGLE", fill=None, stroke=None,
              stroke_weight=1.0, dash="SOLID", text=None, color=None, size=11,
              bold=False, align="CENTER", valign="MIDDLE", line_spacing=None,
              alpha: float = 1.0, rotation: float = 0.0,
              flip_x: bool = False, flip_y: bool = False,
              font: str | None = None,
              text_margin: float | None = None,
              text_fit: str | None = None,
              bullets: int | None = None,
              phrase_wrap: bool = True) -> str:
        """Draw a shape and return its objectId. fill=None means no fill.

        bullets makes the paragraphs from that character index on (0 = all)
        a native Slides list instead of lines starting with a typed "・", so a
        wrapped item lines up under its own text rather than under the glyph.
        Left-aligned text whose lines start with "・" gets the same treatment
        without asking: the typed glyph is dropped and those lines become list
        items. Fitting and the audits count the hanging indent the glyph takes.

        A rounded rectangle whose shorter side runs past MAX_ROUND_SIDE is drawn
        square-cornered instead: Slides scales the corner radius with the shape,
        so a big rounded box turns blobby. See _corner_safe().

        text_fit decides what happens to text that would run past the box
        ("shrink" / "grow" / "none"; defaults to Canvas.text_fit). Slides
        draws overflowing text outside the box rather than clipping it, so
        an unfitted box shows its text displaced. See _fit_text().

        dash is the outline's line style (SOLID / DASH / DOT / DASH_DOT, …). Use a
        dashed rectangle for shapes indicating an "enclosure," like a cloud zone
        boundary.

        font is the font family (defaults to Noto Sans JP). For code blocks, specify
        a monospace font such as "Roboto Mono".

        alpha is the fill opacity (0-1). Used for diagrams that show overlap, like
        Venn diagrams.
        rotation is in degrees; rotates in place around the center. Rotated shapes
        are recorded by their bounding box, so audit (audit_*) checks become somewhat
        conservative.

        **Never put text in a rotated shape.** The text rotates along with it, so at
        180 degrees it comes out upside down, and at 45 degrees it comes out at an
        angle. When using a flipped trapezoid or pentagon, draw the shape without
        text and overlay the text separately with label() (the only exception being
        an intentionally vertical use like label(rotation=270)).
        """
        kind = _corner_safe(kind, w, h)
        if text and rotation % 360 not in (0, 90, 270):
            print(t("  warn: text inside a shape rotated {rotation} degrees will "
                    "rotate with it (\"{head}\"). Draw the shape without text and "
                    "overlay a label()", rotation=rotation, head=str(text)[:12]),
                  file=sys.stderr)
        inset = self._text_inset(text_margin)
        spans: list[tuple[int, int]] = []
        if text:
            text, spans = self._bullet_spans(str(text), bullets, align)
        hang = self._bullet_hang(size) if spans else 0.0
        # A list's paragraphs are its items: a break inserted here would
        # start a new item, so a caller that adds bullets later turns it off
        if text and not spans and phrase_wrap and rotation % 360 == 0:
            text = self._phrase_wrap(text, w, h, size, inset, line_spacing)
        if hang:
            # Fitting must also leave room for the glyph's minimum inset
            hang += max(0.0, self.BULLET_MIN_INSET - self._text_inset(text_margin))
        if text:
            y, h, size, inset_start, inset_end = self._fit_text(
                text, y, w - hang, h, size=size, inset=inset,
                line_spacing=line_spacing, valign=valign, rotation=rotation,
                mode=text_fit, align=align)
        else:
            inset_start = inset_end = inset
        oid = self._oid("s")
        reqs = [{"createShape": {
            "objectId": oid, "shapeType": kind,
            "elementProperties": self._elem_props(
                x, y, w, h, rotation, flip_x, flip_y)}}]

        props, fields = {}, []
        if fill is None:
            props["shapeBackgroundFill"] = {"propertyState": "NOT_RENDERED"}
            fields.append("shapeBackgroundFill")
        else:
            props["shapeBackgroundFill"] = self._solid(fill, alpha)
            fields.append("shapeBackgroundFill.solidFill")
        if stroke is None:
            props["outline"] = {"propertyState": "NOT_RENDERED"}
            fields.append("outline")
        else:
            props["outline"] = {
                "outlineFill": self._solid(stroke),
                "weight": {"magnitude": int(stroke_weight * _auth.EMU_PER_PT), "unit": "EMU"},
                "dashStyle": dash,
            }
            fields.append("outline")
        props["contentAlignment"] = valign
        fields.append("contentAlignment")
        if text:
            # NONE is the only fitting the API accepts, and the one the text
            # was fitted for above. Stating it keeps the PPTX export the same
            props["autofit"] = {"autofitType": "NONE"}
            fields.append("autofit.autofitType")
        # A plain TEXT_BOX defaults to "no fill, no outline, top-aligned," so a
        # request that just specifies the same thing can be skipped entirely (this
        # covers most calls to label())
        if not (kind == "TEXT_BOX" and fill is None and stroke is None
                and valign == _DEFAULT_VALIGN["TEXT_BOX"]):
            reqs.append({"updateShapeProperties": {
                "objectId": oid, "shapeProperties": props,
                "fields": ",".join(fields)}})

        if text:
            reqs.append({"insertText": {"objectId": oid, "text": text}})
            if hang:
                # Before the text style, which then also sizes and colors the
                # glyph (bullets created after it keep the preset's 14pt Arial)
                reqs += [{"createParagraphBullets": {
                    "objectId": oid, "textRange": self._api_range(text, s, e),
                    "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE"}} for s, e in spans]
            fg = color or (readable_on(fill) if fill else self.P.text)
            reqs.append({"updateTextStyle": {
                "objectId": oid,
                "style": {
                    "fontFamily": font or self.default_font(),
                    "fontSize": {"magnitude": size, "unit": "PT"},
                    "bold": bold,
                    "foregroundColor": {"opaqueColor": {"rgbColor": _auth.hex_to_rgb(fg)}},
                },
                "textRange": {"type": "ALL"},
                "fields": "fontFamily,fontSize,bold,foregroundColor",
            }})
            pstyle, pfields = {"alignment": align}, ["alignment"]
            if line_spacing:
                pstyle["lineSpacing"] = line_spacing
                pfields.append("lineSpacing")
            indent = _auth.indent_sides(self.TEXT_INSET_X - inset_start,
                                        self.TEXT_INSET_X - inset_end)
            pstyle.update(indent)
            pfields += list(indent)
            # If no line spacing or tightening was asked for and alignment is
            # already the default, the paragraph style doesn't need touching
            if line_spacing or indent or align != _default_align(kind):
                reqs.append({"updateParagraphStyle": {
                    "objectId": oid, "style": pstyle,
                    "textRange": {"type": "ALL"}, "fields": ",".join(pfields)}})
            if hang:
                # The glyph sits where a plain line would start and the text
                # hangs one glyph width further in, on every wrapped line
                # A tightly packed cell would put the glyph on its border, so
                # it keeps at least BULLET_MIN_INSET from the frame's edge
                base = (-(self.TEXT_INSET_X - inset_start)
                        + max(0.0, self.BULLET_MIN_INSET - inset_start)) * 72.0
                first = base + self.BULLET_GLYPH_SHIFT * 72.0
                reqs += [{"updateParagraphStyle": {
                    "objectId": oid,
                    "style": {"indentFirstLine": {"magnitude": first, "unit": "PT"},
                              "indentStart": {"magnitude": base + hang * 72.0,
                                              "unit": "PT"}},
                    "textRange": self._api_range(text, s, e),
                    "fields": "indentFirstLine,indentStart"}} for s, e in spans]

        self.deck.requests += reqs
        self._seq += 1
        box = self._aabb(x, y, w, h, rotation)
        self.rects[oid] = (*box, kind)
        self.elements.append((oid, kind))
        # A semi-transparent fill lets text underneath show through, so it isn't
        # treated as "hiding" it
        if fill is not None and alpha >= 0.9:
            self.solids.append({"rect": box, "seq": self._seq,
                                "name": (text or kind).replace("\n", " ")[:20]})
        if text:
            # Text inside a rotated box has its line-flow direction changed, so
            # judging by the bounding box isn't reliable. For 90/270 degrees,
            # evaluate with width and height swapped
            trect = (box[0], box[1], h, w) if rotation % 180 == 90 else box
            self.texts[oid] = {"rect": trect, "kind": kind, "text": text,
                               "size": size, "ls": line_spacing or 100,
                               "fill": fill is not None and alpha >= 0.9,
                               "align": align, "valign": valign,
                               # the audit subtracts inset per side; the mean
                               # of the two sides gives the same column width
                               "inset": (inset_start + inset_end + hang) / 2,
                               "seq": self._seq}
        return oid

    def _phrase_wrap(self, text, w, h, size, inset, line_spacing) -> str:
        """Break each Japanese line between phrases (_text.wrap_phrases).

        Slides breaks Japanese at any character, which splits words and can
        leave one on a line by itself. A phrase break can cost a line; when
        the box has no height for it, the text is left for Slides to wrap.
        A list is left alone: a break there would start a new item.
        """
        if not self.PHRASE_WRAP:
            return text
        col = w - inset * 2
        if col <= 0:
            return text
        per = col * 72.0 / size
        out = "\n".join(wrap_phrases(ln, col, size) if self._em(ln) > per else ln
                        for ln in text.split("\n"))
        if out == text:
            return text
        # Only a break that settles every line is kept: a phrase still too
        # wide for the column would be broken by Slides anyway, and text the
        # box has no height for would make fitting shrink and re-wrap it
        if wrapped_lines(out, col, size) != out.count("\n") + 1:
            return text
        if text_height(out, w, size, line_spacing=line_spacing or 100,
                       inset=inset, line_em=self.LINE_EM) > h:
            return text
        return out

    def box(self, x, y, w, h, text=None, **kw) -> str:
        """Rounded box. Defaults to a pale fill with a primary-colored outline.

        Rounded only while it stays small; a large one squares off (_corner_safe).
        """
        kw.setdefault("kind", "ROUND_RECTANGLE")
        kw.setdefault("fill", self.P.surface)
        kw.setdefault("stroke", self.P.border)
        return self.shape(x, y, w, h, text=text, **kw)

    def solid(self, x, y, w, h, text=None, **kw) -> str:
        """Filled box (for headings). Squares off once it is large (_corner_safe)."""
        kw.setdefault("kind", "ROUND_RECTANGLE")
        kw.setdefault("fill", self.P.primary)
        kw.setdefault("bold", True)
        return self.shape(x, y, w, h, text=text, **kw)

    def label(self, x, y, w, h, text, *, size=10, color=None, bold=False,
              align="START", valign="TOP", line_spacing=None, rotation=0,
              font=None, text_fit=None, bullets=None) -> str:
        """Text with no outline or fill. rotation=270 can be used for things like a vertical axis label.

        bullets=0 makes every line a native list item (see shape)."""
        return self.shape(x, y, w, h, kind="TEXT_BOX", fill=None, stroke=None,
                          text=text, size=size, color=color or self.P.text, bold=bold,
                          align=align, valign=valign, line_spacing=line_spacing,
                          rotation=rotation, font=font, text_fit=text_fit,
                          bullets=bullets)

    def band(self, x, y, w, h, *, fill=None, kind="ROUND_RECTANGLE",
             stroke=None) -> str:
        """Background band. Used to group parts of a diagram.

        `kind="RECTANGLE"` gives a square-cornered backdrop. Use it in cases where
        rounded corners wouldn't match the original template artwork, such as a
        white card laid under a cover page or section divider. A band deeper than
        MAX_ROUND_SIDE squares off on its own (_corner_safe).
        """
        return self.shape(x, y, w, h, kind=kind,
                          fill=fill or self.P.surfaceAlt, stroke=stroke)

    # ---- Code blocks ----

    # VS Code Dark+ style. Satisfies a contrast ratio of 4.5:1 or higher against the dark CODE_BG background
    CODE_BG, CODE_FG = "#1F2933", "#E8ECF1"
    _CODE_STYLES = {
        "comment": "#7DBA7D",   # comment (green)
        "string":  "#E2A37E",   # string (orange)
        "keyword": "#6FB6EA",   # keyword (blue)
        "number":  "#B5CEA8",   # number (light green)
        "type":    "#56C9B4",   # type/class (teal)
        "func":    "#DCDCAA",   # function/method (yellow)
        "anno":    "#D19FD3",   # annotation/directive (purple)
        "prop":    "#9CDCFE",   # property name/flag (light blue)
    }
    # Per-language lexical rules. Earlier entries take priority (comments and strings are placed first)
    _CODE_RULES = {
        "java": [
            ("comment", r"//[^\n]*"),
            ("string", r'"(?:[^"\\\n]|\\.)*"'),
            ("anno", r"@\w+"),
            ("keyword", r"\b(?:public|class|extends|return|try|catch|new|"
                        r"if|else|null|int|long|void|static|final|import)\b"),
            ("number", r"\b\d[\d_.]*[FLfl]?\b"),
            ("type", r"\b[A-Z][A-Za-z0-9_]*\b"),
            ("func", r"\b[a-z]\w*(?=\()"),
        ],
        "graphql": [
            ("comment", r"#[^\n]*"),
            ("string", r'"(?:[^"\\\n]|\\.)*"'),
            ("anno", r"@\w+"),
            ("keyword", r"\b(?:query|mutation|true|false)\b"),
            ("number", r"\b\d+\b"),
            ("prop", r"\b\w+(?=\s*:)"),
        ],
        "json": [
            ("prop", r'"(?:[^"\\\n]|\\.)*"(?=\s*:)'),
            ("string", r'"(?:[^"\\\n]|\\.)*"'),
            ("keyword", r"\b(?:true|false|null)\b"),
            ("number", r"-?\b\d[\d.]*\b"),
        ],
        # Shell. Leave the contents of double quotes untouched so SQL keywords can
        # still be picked up (for TableStore's --statement "CREATE TABLE …")
        "bash": [
            ("comment", r"#[^\n]*"),
            ("string", r"'[^'\n]*'"),
            ("prop", r"(?<!\w)--[\w-]+"),
            ("func", r"(?<=\$ )[\w./-]+|\bhistory(?=\()"),
            ("keyword", r"\b(?:CREATE|TABLE|INSERT|INTO|VALUES|SELECT|FROM|"
                        r"JOIN|ON|WHERE|UPDATE|SET|PRIMARY|KEY|STRING|LIMIT)\b"),
        ],
    }

    @classmethod
    def _highlight(cls, code: str, lang: str):
        """List of (start, end, hex). Indices match UTF-16 units (code containing
        characters outside the BMP is not expected)."""
        rules = cls._CODE_RULES.get(lang)
        if not rules:
            return []
        if any(ord(ch) > 0xFFFF for ch in code):
            print(t("  warn: code_block contains characters outside the BMP "
                    "(emoji etc.). Slides API text ranges are in UTF-16 units, "
                    "so highlight ranges may shift"), file=sys.stderr)
        pattern = "|".join(f"(?P<{name}_{i}>{rx})"
                           for i, (name, rx) in enumerate(rules))
        spans = []
        for m in re.finditer(pattern, code):
            kind = m.lastgroup.rsplit("_", 1)[0]
            spans.append((m.start(), m.end(), cls._CODE_STYLES[kind]))
        return spans

    def code_block(self, x, y, w, h, code, *, lang="java", size=7.5,
                   line_spacing=104, bg=None, fg=None,
                   font=None) -> str:
        """Code panel with syntax highlighting.

        lang is a key into _CODE_RULES (java / graphql / json / bash). Unknown
        languages are drawn in a single color. Estimate height using the effective
        line height (fontSize × lineSpacing × about 1.45).
        """
        # Keep the corners square (rounded corners would visually eat into the
        # indentation of the first and last lines, and wouldn't match the
        # square-corner convention used by other cards)
        oid = self.shape(x, y, w, h, kind="RECTANGLE",
                         fill=bg or self.CODE_BG, stroke=None, text=code,
                         size=size, color=fg or self.CODE_FG, align="START",
                         valign="MIDDLE", line_spacing=line_spacing,
                         font=font or self.mono_font())
        for start, end, color in self._highlight(code, lang):
            self.deck.requests.append({"updateTextStyle": {
                "objectId": oid,
                "style": {"foregroundColor": {
                    "opaqueColor": {"rgbColor": _auth.hex_to_rgb(color)}}},
                "textRange": {"type": "FIXED_RANGE",
                              "startIndex": start, "endIndex": end},
                "fields": "foregroundColor"}})
        return oid

    # ---- Lines and arrows ----

    def line(self, x1, y1, x2, y2, *, color=None, weight=1.25,
             end_arrow="NONE", start_arrow="NONE", dashed=False,
             free=False, _anchored=False) -> str:
        """Draw a line by specifying coordinates directly.

        **Do not use this to join two boxes.** Typed coordinates drift off
        the boxes they are meant to join (the arrow floats short of a box, or
        ends on its caption). Join boxes with vlink() / hlink() (straight,
        parallel-friendly), elbow() (right-angled), link() (diagonal) or
        connect() (bound by the API) — they compute the ends from the boxes.

        free=True explicitly marks "a line that correctly doesn't touch any shape"
        (axes, dividers, etc.). _anchored=True claims both ends sit on a shape
        edge; audit_connectors() holds it to that (CONN_ANCHOR_TOL). Pass a
        pair, e.g. _anchored=(True, False), to claim only one end.
        """
        oid = self._oid("l")
        # A STRAIGHT line is drawn from the element rectangle's "top-left to
        # bottom-right." To represent an arbitrary direction, normalize to the
        # bounding box and then flip per axis. Without the flip, the arrowhead
        # ends up on the opposite side from what was intended.
        x, y = min(x1, x2), min(y1, y2)
        w, h = max(abs(x2 - x1), 0.001), max(abs(y2 - y1), 0.001)
        sx = -1 if x2 < x1 else 1
        sy = -1 if y2 < y1 else 1
        props = self._elem_props(x, y, w, h)
        props["transform"] = {
            "scaleX": sx, "scaleY": sy,
            "translateX": _auth.inches(x + (w if sx < 0 else 0)),
            "translateY": _auth.inches(y + (h if sy < 0 else 0)),
            "unit": "EMU",
        }
        self.deck.requests += [
            {"createLine": {"objectId": oid, "lineCategory": "STRAIGHT",
                            "elementProperties": props}},
            {"updateLineProperties": {
                "objectId": oid,
                "lineProperties": {
                    "lineFill": self._solid(color or self.P.muted),
                    "weight": {"magnitude": int(weight * _auth.EMU_PER_PT), "unit": "EMU"},
                    "dashStyle": "DASH" if dashed else "SOLID",
                    "startArrow": start_arrow,
                    "endArrow": end_arrow,
                },
                "fields": "lineFill,weight,dashStyle,startArrow,endArrow",
            }},
        ]
        self._seq += 1
        self.connectors.append({
            "oid": oid, "p1": (x1, y1), "p2": (x2, y2),
            "free": free and not any(_ends(_anchored)),
            "anchored": _ends(_anchored),
            "seq": self._seq,
        })
        # Lines live only in `connectors`, so they are registered here too;
        # otherwise a flow's arrows would be left out of its group
        self.elements.append((oid, "LINE"))
        return oid

    def arrow(self, x1, y1, x2, y2, **kw) -> str:
        kw.setdefault("end_arrow", "FILL_ARROW")
        return self.line(x1, y1, x2, y2, **kw)

    # ---- Connectors that attach to shapes ----

    @staticmethod
    def _center(rect):
        x, y, w, h = rect[:4]
        return x + w / 2, y + h / 2

    @classmethod
    def _site_point(cls, rect, site):
        x, y, w, h = rect[:4]
        return {
            cls.SITE_TOP: (x + w / 2, y),
            cls.SITE_LEFT: (x, y + h / 2),
            cls.SITE_BOTTOM: (x + w / 2, y + h),
            cls.SITE_RIGHT: (x + w, y + h / 2),
        }[site]

    @classmethod
    def _facing_site(cls, src, dst):
        """Return the connection site on the side facing dst, as seen from src."""
        ax, ay = cls._center(src)
        bx, by = cls._center(dst)
        dx, dy = bx - ax, by - ay
        if abs(dx) >= abs(dy):
            return cls.SITE_RIGHT if dx > 0 else cls.SITE_LEFT
        return cls.SITE_BOTTOM if dy > 0 else cls.SITE_TOP

    def edge_point(self, rect_or_id, toward, *, gap=0.0):
        """Return the point where a line from the rectangle's center toward
        toward(=(x, y)) crosses the edge.

        If gap is given, offset outward by that amount (so the arrowhead doesn't
        dig into the outline).
        """
        rect = self.rects.get(rect_or_id) if isinstance(rect_or_id, str) else rect_or_id
        if rect is None:
            raise ValueError(t("Shape has no recorded geometry: {id}", id=rect_or_id))
        cx, cy = self._center(rect)
        w, h = rect[2], rect[3]
        dx, dy = toward[0] - cx, toward[1] - cy
        if dx == 0 and dy == 0:
            return cx, cy
        sx = (w / 2) / abs(dx) if dx else float("inf")
        sy = (h / 2) / abs(dy) if dy else float("inf")
        s = min(sx, sy)
        px, py = cx + dx * s, cy + dy * s
        if gap:
            L = math.hypot(dx, dy)
            px += dx / L * gap
            py += dy / L * gap
        return px, py

    def connect(self, src, dst, *, color=None, weight=1.4, dashed=False,
                end_arrow="FILL_ARROW", start_arrow="NONE",
                category="STRAIGHT", start_site=None, end_site=None) -> str:
        """Connect two shapes **as an API-level connector**.

        src / dst are objectIds returned by shape() or similar. Because they're
        bound to the shapes on the Google Slides side, the line follows if a shape
        is moved later. The connection site is chosen automatically from the
        relative position (0=top 1=left 2=bottom 3=right).

        category="BENT" produces an elbow (right-angle bend). For one-to-many
        fan-out, BENT routes are less likely to cross each other.
        """
        ra, rb = self.rects.get(src), self.rects.get(dst)
        if ra is None or rb is None:
            raise ValueError(t("connect() can only join shapes drawn by this Canvas"))
        s_site = self._facing_site(ra, rb) if start_site is None else start_site
        e_site = self._facing_site(rb, ra) if end_site is None else end_site
        p1 = self._site_point(ra, s_site)
        p2 = self._site_point(rb, e_site)

        oid = self._oid("c")
        # Setting a connection lets the API side determine the position, but in
        # case the connection doesn't take effect, also create the initial shape
        # at the actual coordinates between the sites so the line doesn't end up
        # stuck at the origin
        x, y = min(p1[0], p2[0]), min(p1[1], p2[1])
        w = max(abs(p2[0] - p1[0]), 0.001)
        h = max(abs(p2[1] - p1[1]), 0.001)
        props = self._elem_props(x, y, w, h)
        props["transform"] = {
            "scaleX": -1 if p2[0] < p1[0] else 1,
            "scaleY": -1 if p2[1] < p1[1] else 1,
            "translateX": _auth.inches(x + (w if p2[0] < p1[0] else 0)),
            "translateY": _auth.inches(y + (h if p2[1] < p1[1] else 0)),
            "unit": "EMU",
        }
        self.deck.requests += [
            {"createLine": {"objectId": oid, "lineCategory": category,
                            "elementProperties": props}},
            {"updateLineProperties": {
                "objectId": oid,
                "lineProperties": {
                    "startConnection": {"connectedObjectId": src,
                                        "connectionSiteIndex": s_site},
                    "endConnection": {"connectedObjectId": dst,
                                      "connectionSiteIndex": e_site},
                    "lineFill": self._solid(color or self.P.primary),
                    "weight": {"magnitude": int(weight * _auth.EMU_PER_PT), "unit": "EMU"},
                    "dashStyle": "DASH" if dashed else "SOLID",
                    "startArrow": start_arrow,
                    "endArrow": end_arrow,
                },
                "fields": ("startConnection,endConnection,lineFill,weight,"
                           "dashStyle,startArrow,endArrow"),
            }},
        ]
        self._seq += 1
        self.connectors.append({"oid": oid, "p1": p1, "p2": p2,
                                "free": True, "anchored": True,
                                "bound": True, "seq": self._seq})
        return oid

    # ---- Connector self-checks ----

    # Judgment thresholds (inches)
    CONN_REACH = 0.22       # farther than this from any shape counts as "not connected"
    CONN_BURY = 0.06        # deeper than this inside a shape counts as "buried"
    CONN_CONTAINER = 6.0    # shapes with area beyond this are treated as containers and excluded from the check
    # An anchored line (link() / vlink() / hlink() / _anchored=True) claims its
    # ends sit on a shape's edge. Allow only this much air (or overlap) at
    # each end; anything more renders as a visibly floating or buried arrow
    CONN_ANCHOR_TOL = 0.08

    @staticmethod
    def _dist_to_rect(px, py, rect):
        """Signed distance from a point to the rectangle's boundary. Negative means inside (the amount of overlap)."""
        x, y, w, h = rect[:4]
        dx = max(x - px, 0.0, px - (x + w))
        dy = max(y - py, 0.0, py - (y + h))
        if dx > 0 or dy > 0:
            return (dx * dx + dy * dy) ** 0.5
        return -min(px - x, (x + w) - px, py - y, (y + h) - py)

    def audit_connectors(self) -> list[str]:
        """Enumerate connectors whose endpoints don't touch a shape. Returns an
        empty list if there's no problem.

        The Slides API just takes line coordinates as given and doesn't validate
        their position relative to shapes. So "the arrow is floating" or "it's
        buried in the outline" wouldn't be noticed until the deck is generated and
        the thumbnail is checked. This catches it at the coordinate stage instead.

        Excluded from the check:
          - lines marked free=True (axes, tick marks, leader lines, etc., where not
            touching is correct)
          - lines drawn with connect() (bound to shapes by the API)
          - text boxes (no visible boundary)
          - shapes with a large area (containers like zones; it's normal for an
            arrow to pass through them)

        Anchored lines (link() / vlink() / hlink() / elbow(), or a hand-placed
        line with _anchored=True) get the strict check: each end must sit on
        the edge of a shape — containers included — within CONN_ANCHOR_TOL.
        A hand-typed coordinate that lands near a label or an icon's caption
        is exactly the "arrow that does not quite connect" this exists for.
        """
        edges = [r for r in self.rects.values() if r[4] != "TEXT_BOX"]
        targets = [r for r in edges if r[2] * r[3] <= self.CONN_CONTAINER]
        out = []
        for conn in self.connectors:
            if conn.get("bound"):
                continue
            ends = conn.get("anchored")
            if ends and any(ends):
                for name, p, on in ((t("start point"), conn["p1"], ends[0]),
                                    (t("end point"), conn["p2"], ends[1])):
                    if not on or not edges:
                        continue
                    gap = min((self._dist_to_rect(p[0], p[1], r) for r in edges),
                              key=abs)
                    if abs(gap) > self.CONN_ANCHOR_TOL:
                        out.append(t(
                            "The {endpoint} of an anchored arrow is {gap:.2f}in "
                            "off the nearest shape edge; join boxes with "
                            "vlink() / hlink() / link() instead of typed "
                            "coordinates", endpoint=name, gap=abs(gap)))
                continue
            if conn["free"] or not targets:
                continue
            for name, p in ((t("start point"), conn["p1"]),
                            (t("end point"), conn["p2"])):
                near = min((self._dist_to_rect(p[0], p[1], r) for r in targets),
                           key=abs)
                if near > self.CONN_REACH:
                    out.append(t("The {endpoint} of a connector does not touch any "
                                 "shape (nearest shape is {near:.2f}in away)",
                                 endpoint=name, near=near))
                elif near < -self.CONN_BURY:
                    out.append(t("The {endpoint} of a connector is buried inside a "
                                 "shape ({depth:.2f}in deep)",
                                 endpoint=name, depth=-near))
        return out

    # Thresholds for overlap / text-overflow checks
    OVERLAP_MIN = 0.010     # report if the overlapping area (in^2) is at least this much
    OVERLAP_RATIO = 0.06    # lower bound on the overlap ratio relative to the smaller area
    # Length (in) of a line running through text. It's normal for an arrowhead's
    # tip to graze the edge of a character, so only catch lines that "run through"
    # more than this
    LINE_CROSS_MIN = 0.06
    # Break Japanese text between phrases rather than at any character
    PHRASE_WRAP = True
    TEXT_SLACK = 0.04       # allowance (in) against the text's required height
    TABLE_GAP = 0.03        # in: clear space kept between text and a table
    LINE_EM = _LINE_EM      # measured line height at lineSpacing 100 (see _text.LINE_EM)
    # Sizing a value to a short box leaves room for the frame's top/bottom inset,
    # so it keeps the roomier font-metric factor rather than the bare line height
    VALUE_EM = 1.45

    _em = staticmethod(em)

    @staticmethod
    def _overlap_area(a, b):
        ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
        oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
        return (ox * oy) if (ox > 0 and oy > 0) else 0.0

    @staticmethod
    def _segment_in_rect(p1, p2, rect) -> float:
        """Return the length (in) of the segment that lies inside the rectangle.
        0 if it merely touches.

        Clips to the parameter t range using Liang-Barsky, and measures the length
        of the remaining interval.
        """
        x, y, w, h = rect
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        t0, t1 = 0.0, 1.0
        for p, q in ((-dx, p1[0] - x), (dx, x + w - p1[0]),
                     (-dy, p1[1] - y), (dy, y + h - p1[1])):
            if p == 0:
                if q < 0:
                    return 0.0     # parallel to the edge, running outside
                continue
            r = q / p
            if p < 0:
                if r > t1:
                    return 0.0
                t0 = max(t0, r)
            else:
                if r < t0:
                    return 0.0
                t1 = min(t1, r)
        if t1 <= t0:
            return 0.0
        return (t1 - t0) * math.hypot(dx, dy)

    @staticmethod
    def _contains(outer, inner, slack=0.02):
        return (inner[0] >= outer[0] - slack and inner[1] >= outer[1] - slack
                and inner[0] + inner[2] <= outer[0] + outer[2] + slack
                and inner[1] + inner[3] <= outer[1] + outer[3] + slack)

    # Slides' default text-box inset (0.1in on each side). Dividing by the width
    # without subtracting this overestimates "characters per line" by 1-2
    # characters, so the check passes through text that actually wraps.
    #
    # The vertical inset (0.05in) is **not** subtracted. Slides draws text that
    # overflows the box vertically without clipping it, so subtracting it would
    # make single-line labels false-positive across the board (measured: a single
    # line at 9.5pt renders fine in a 0.24in box).
    TEXT_INSET_X = 0.10

    # Indent of the text after a list glyph, as a multiple of the font size
    BULLET_HANG_EM = 1.15
    # How far right of the paragraph's start the glyph's indent is set. Slides
    # draws a list glyph about this far left of where a plain line starts
    # (measured at 8, 9 and 12pt), so without it the glyph juts out
    BULLET_GLYPH_SHIFT = 0.07

    BULLET_MIN_INSET = 0.06

    def _bullet_hang(self, size: float) -> float:
        """Width in inches a list glyph and its gap take at *size* pt."""
        return size * self.BULLET_HANG_EM / 72.0

    TYPED_BULLET = "・"

    @classmethod
    def _bullet_spans(cls, text: str, start: int | None,
                      align: str) -> tuple[str, list[tuple[int, int]]]:
        """The text to insert and the (start, end) character spans to list.

        With *start*, every paragraph from that index on is a list item. Without
        it, runs of left-aligned lines starting with a typed "・" are, and the
        typed glyph is dropped. Centered or right-aligned text is left alone: a
        list there would not line up with anything.
        """
        if start is not None:
            return text, [(start, len(text))]
        if align != "START" or cls.TYPED_BULLET not in text:
            return text, []
        lines, spans, pos, run = [], [], 0, None
        for ln in text.split("\n"):
            typed = ln.startswith(cls.TYPED_BULLET) and ln[1:].strip()
            if typed:
                ln = ln[1:].lstrip()
                run = pos if run is None else run
            elif run is not None:
                spans.append((run, pos - 1))
                run = None
            lines.append(ln)
            pos += len(ln) + 1
        if run is not None:
            spans.append((run, pos - 1))
        return "\n".join(lines), spans

    @staticmethod
    def _api_range(text: str, start: int, end: int) -> dict:
        """The API text range for characters *start*..*end* of *text*.

        API indexes count UTF-16 code units, not Python characters.
        """
        if start == 0 and end >= len(text):
            return {"type": "ALL"}
        u = lambda i: len(text[:i].encode("utf-16-le")) // 2  # noqa: E731
        return {"type": "FIXED_RANGE", "startIndex": u(start), "endIndex": u(end)}

    def _text_inset(self, override: float | None = None) -> float:
        """The inner margin to assume for text, in inches (per side).

        Slides bakes TEXT_INSET_X into every text frame and offers no way to
        change it, so a smaller margin is produced by pulling the text back
        out with a negative indent (see indent_style). Resolution order:
        the call's own text_margin, then the canvas-wide one, then Slides'.
        """
        m = override if override is not None else self.text_margin
        return self.TEXT_INSET_X if m is None else max(0.0, float(m))

    def _fit_text(self, text, y, w, h, *, size, inset, line_spacing, valign,
                  rotation, mode, align="CENTER"):
        """Fit text to its box before the shape is created.

        Returns (y, h, size, inset_start, inset_end). The margin is tightened
        only on the side the text is not aligned to — START text keeps its
        left edge where the rest of the page has it, END text its right edge;
        CENTER (and rotated) text is tightened on both sides.

        The API cannot enable Slides' own "shrink text on overflow" or
        "resize shape to fit text" (autofitType takes only NONE), and Slides
        draws what overflows outside the box — above and below a MIDDLE box,
        upward from a BOTTOM one. So the fitting is reproduced here with the
        same line model the audit uses:

        - "shrink" ... tighten the inner margin down to _text.MIN_FIT_INSET,
          then shrink the font in 0.5pt steps down to min_font_size
        - "grow" ... keep the font and heighten the box, holding the edge the
          text is anchored to. A rotated shape is shrunk instead, since its
          box would grow sideways
        - "none" ... leave it; the audit reports the overflow

        Text that already fits is returned untouched, so a page that fits
        draws exactly as before. What changed is noted in fit_notes.
        """
        mode = mode or self.text_fit or DEFAULT_FIT
        if mode not in FIT_MODES:
            raise ValueError(t("unknown text_fit '{mode}' (use one of: {modes})",
                               mode=mode, modes=", ".join(FIT_MODES)))
        if mode == "none":
            return y, h, size, inset, inset
        sideways = rotation % 180 == 90
        fw, fh = (h, w) if sideways else (w, h)
        ls = line_spacing or 100
        one_side = align in ("START", "END") and not rotation

        def sides(i):
            if not one_side:
                return i, i
            return (inset, i) if align == "START" else (i, inset)

        def need(s, i):
            return text_height(text, fw, s, line_spacing=ls,
                               inset=sum(sides(i)) / 2, line_em=self.LINE_EM)

        head = text.replace("\n", " ")[:22]
        if mode == "grow" and not rotation:
            n = need(size, inset)
            if n + FIT_INSET_Y > h:
                ny, nh = grow_box(y, h, n + FIT_INSET_Y, valign)
                self.fit_notes.append(t(
                    "Box grown to fit its text (height {h0:.2f}→{h1:.2f}in): "
                    "\"{text}\"", h0=h, h1=nh, text=head))
                return ny, nh, size, inset, inset
            return y, h, size, inset, inset
        # No slack: whole lines must fit the frame. The block's small top offset
        # (FIT_INSET_Y) then lands in the frame's own bottom inset, while a
        # one-line label in a tight box — which Slides draws fine — is left alone
        fit = fit_box(need, fh, size, inset, min_size=self.min_font_size)
        detail = describe_fit(size, inset, fit)
        if detail:
            self.fit_notes.append(t("Text fitted to its box ({detail}): \"{text}\"",
                                    detail=detail, text=head))
        return (y, h, fit.size, *sides(fit.inset))

    # A text entry never changes after it is registered, so its measurements are
    # computed once and kept on the entry. The overlap audit compares every pair
    # of labels; without this, each label's rectangle is rebuilt once per pair
    def _line_widths(self, m):
        widths = m.get("_ems")
        if widths is None:
            widths = m["_ems"] = [self._em(ln) for ln in m["text"].split("\n")]
        return widths

    def _text_lines(self, m):
        """Return the number of lines accounting for wrapping, and the number of characters that fit per line."""
        w = max(m["rect"][2] - m.get("inset", self.TEXT_INSET_X) * 2, 0.01)
        per = (w * 72.0) / m["size"]
        if per <= 0:
            return 1, per
        n = 0
        for e in self._line_widths(m):
            n += _line_count(e, per)
        return n, per

    def _ink_rect(self, m):
        """The rectangle actually occupied by the text (or the fill).

        A filled shape is opaque across its whole rectangle. An unfilled label only
        looks at the range the text actually occupies, since even with a wide box,
        short centered text won't collide with its neighbor.
        """
        if m["fill"]:
            return tuple(m["rect"])
        return self._glyph_rect(m)

    def _glyph_rect(self, m):
        """The rectangle the characters themselves occupy. Doesn't look at fill.

        Even for a filled shape, whether a line crossing through it **overlaps the
        text** is determined by the character positions, not the box. _ink_rect
        treats a filled shape as an opaque panel (needed for the hidden-text
        check), so use this one instead for checks that only need the character
        range.
        """
        cached = m.get("_glyph")
        if cached is not None:
            return cached
        x, y, w, h = m["rect"]
        lines, per = self._text_lines(m)
        longest = max(self._line_widths(m), default=0)
        tw = min(w, min(longest, per) * m["size"] / 72.0
                 + m.get("inset", self.TEXT_INSET_X))
        th = min(h, lines * m["size"] * self.LINE_EM * (m["ls"] / 100.0) / 72.0)
        if m["align"] == "CENTER":
            x += (w - tw) / 2
        elif m["align"] == "END":
            x += w - tw
        if m["valign"] == "MIDDLE":
            y += (h - th) / 2
        elif m["valign"] in ("BOTTOM", "END"):
            y += h - th
        m["_glyph"] = (x, y, tw, th)
        return m["_glyph"]

    def audit_overlaps(self) -> list[str]:
        """Report places where text is hidden or colliding.

        Slides draws elements created later on top. So:

        1. **Hidden** ... an opaque shape drawn after some text covers that text.
           The typical case is a banner or zone that creeps into the block right
           before it.
        2. **Collision** ... unfilled labels colliding with each other, judged by
           the actual character range.
        3. **A line piercing text** ... a connector or arrow running across text.
           Lines have no draw order (they're not recorded as filled shapes) and
           fall under neither 1 nor 2, so they need to be checked separately.

        Judged by "the range the text actually occupies" rather than the box, so a
        label with generous padding that only slightly overlaps its neighbor isn't
        reported.
        """
        items = sorted(self.texts.values(), key=lambda m: m["seq"])
        out, seen = [], set()

        def record(msg, key):
            if key not in seen:
                seen.add(key)
                out.append(msg)

        # 1. A filled shape drawn later covers the text
        for a in items:
            ra = self._ink_rect(a)
            ta = a["text"].replace("\n", " ")[:20]
            for sol in self.solids:
                if sol["seq"] <= a["seq"]:
                    continue
                area = self._overlap_area(ra, sol["rect"])
                if area < self.OVERLAP_MIN:
                    continue
                if area / max(ra[2] * ra[3], 1e-9) < self.OVERLAP_RATIO:
                    continue
                record(t("Text is hidden behind a shape drawn later ({area:.3f}in²): "
                         "\"{text}\" is covered by \"{cover}\"",
                         area=area, text=ta, cover=sol["name"]),
                       ("hide", ta, sol["name"]))

        # 2. Collision between unfilled labels
        labels = [m for m in items if not m["fill"]]
        for i, a in enumerate(labels):
            ra = self._ink_rect(a)
            for b in labels[i + 1:]:
                rb = self._ink_rect(b)
                area = self._overlap_area(ra, rb)
                if area < self.OVERLAP_MIN:
                    continue
                small = min(ra[2] * ra[3], rb[2] * rb[3])
                if small <= 0 or area / small < self.OVERLAP_RATIO:
                    continue
                ta = a["text"].replace("\n", " ")[:20]
                tb = b["text"].replace("\n", " ")[:20]
                record(t("Text labels collide ({area:.3f}in²): \"{a}\" and \"{b}\"",
                         area=area, a=ta, b=tb), ("hit", *sorted((ta, tb))))

        # 2b. Text set on top of a table. A table grows with its text, so
        # one that runs long ends under the source line or a caption placed
        # where its declared bottom was. Neither is filled, so 1. and 2.
        # don't see it; a table's own cells are keyed by its object id.
        tables = [(oid, r) for oid, r in self.rects.items() if r[4] == "TABLE"]
        for key, a in self.texts.items():
            ra = self._glyph_rect(a)
            for oid, r in tables:
                if key.startswith(oid + "_"):
                    continue
                # Slides sets the glyphs a little lower than the model puts
                # them, so text that only reaches the table's top edge in the
                # model already sits on its header line: keep TABLE_GAP clear.
                tx, ty, tw, th = r[:4]
                across = min(ra[0] + ra[2], tx + tw) - max(ra[0], tx)
                if across < 0.3:
                    continue
                if not (ra[1] + ra[3] > ty - self.TABLE_GAP
                        and ra[1] < ty + th):
                    continue
                area = max(0.0, across) * max(
                    0.0, min(ra[1] + ra[3], ty + th) - max(ra[1], ty - self.TABLE_GAP))
                ta = a["text"].replace("\n", " ")[:20]
                record(t("Text sits on a table that runs into it ({area:.3f}in²): "
                         "\"{text}\"", area=area, text=ta), ("ontable", ta, oid))

        # 3. Lines/arrows running across text
        #
        # It's not uncommon to draw a line first and then place a filled shape on
        # top of it (hub() extends lines from the center to each node's center, and
        # then overlays the node boxes afterward). In this case, the line is hidden
        # under the fill and isn't a defect. If an opaque shape drawn after the
        # line covers that text, don't report it.
        for a in items:
            ga = self._glyph_rect(a)
            if ga[2] <= 0 or ga[3] <= 0:
                continue
            ta = a["text"].replace("\n", " ")[:20]
            for conn in self.connectors:
                inside = self._segment_in_rect(conn["p1"], conn["p2"], ga)
                if inside < self.LINE_CROSS_MIN:
                    continue
                if any(sol["seq"] > conn["seq"] and self._contains(sol["rect"], ga)
                       for sol in self.solids):
                    continue
                record(t("A line runs across text ({length:.2f}in inside): "
                         "\"{text}\"", length=inside, text=ta),
                       ("cross", ta, conn["oid"]))
        return out

    def audit_all(self, *, connectors: bool = True) -> list[str]:
        """Every offline check on this slide, in reporting order.

        The four audits answer different questions and are always wanted
        together; calling them one by one is how a caller ends up silently
        missing one. Pass ``connectors=False`` for a slide drawn without
        connectors, where the endpoint check has nothing to say.
        """
        out = self.audit_bounds()
        if connectors:
            out += self.audit_connectors()
        return out + self.audit_overlaps() + self.audit_text_fit()

    BOUNDS_SLACK = 0.02     # allow overflow up to this amount (rounding error)

    def audit_bounds(self) -> list[str]:
        """Report shapes/lines that go outside the slide.

        Diagram components compute their own coordinates from a given bounding box,
        so even if the box itself fits, the contents inside it can poke outside
        (a ratio miscalculation). This can only be caught by checking per shape.
        """
        out = []
        s = self.BOUNDS_SLACK
        for oid, r in self.rects.items():
            x, y, w, h, kind = r
            over = []
            if x < -s:
                over.append(t("{v:.2f}in past the left edge", v=-x))
            if y < -s:
                over.append(t("{v:.2f}in past the top edge", v=-y))
            if x + w > self.page_w + s:
                over.append(t("{v:.2f}in past the right edge", v=x + w - self.page_w))
            if y + h > self.page_h + s:
                over.append(t("{v:.2f}in past the bottom edge", v=y + h - self.page_h))
            if over:
                name = self.texts.get(oid, {}).get("text", kind)
                out.append(t("A shape extends beyond the slide ({over}): \"{name}\"",
                             over="/".join(over),
                             name=str(name).replace(chr(10), " ")[:20]))
        for conn in self.connectors:
            for p in (conn["p1"], conn["p2"]):
                if not (-s <= p[0] <= self.page_w + s and -s <= p[1] <= self.page_h + s):
                    out.append(t("A line endpoint is outside the slide: "
                                 "({x:.2f}, {y:.2f})", x=p[0], y=p[1]))
        return out

    ORPHAN_EM = 1.0     # if the wrapped last line is at or below this, treat it as "a single stray character"
    ORPHAN_MIN_PER = 2.0    # below this many characters per line the text is a stack, not a paragraph

    def audit_text_fit(self) -> list[str]:
        """Report text that doesn't fit its box, and ugly line wraps.

        1. **Overflow** ... estimate characters per line as "width(pt) ÷
           fontSize(pt)", derive the required height from the number of lines
           needed, and compare it to the declared height. Overflowing text appears
           clipped.
        2. **Orphan line** ... a case where wrapping leaves only 1 character on the
           last line. A break like "...Deplo / y" fits within the box but is
           clearly ugly. Widening the box by a few mm, or tightening the wording,
           fixes it.
        """
        out = []
        for m in self.texts.values():
            h = m["rect"][3]
            lines, per = self._text_lines(m)
            if per <= 0:
                continue
            need = lines * m["size"] * self.LINE_EM * (m["ls"] / 100.0) / 72.0
            if need > h + self.TEXT_SLACK:
                txt = m["text"].replace("\n", " ")[:22]
                out.append(t("Too much text for the box (needs {need:.2f}in > box "
                             "{h:.2f}in / {lines} lines): \"{text}\"",
                             need=need, h=h, lines=lines, text=txt))
                continue
            if per < self.ORPHAN_MIN_PER:
                # A box this narrow holds one character per line — a vertical
                # axis label, say. Every line is a "stray character" there, so
                # the rule below would fire on the design rather than a defect.
                # Overflow above still covers a stack that runs past its box
                continue
            word = _widest_word(m["text"], self._em)
            if word and self._em(word) > per + _EM_EPS:
                # A word wider than its box breaks inside the word: "1,2 /
                # 34" or digits stacked one per line. Slides wraps it
                # silently, and the box can still be tall enough
                out.append(t("A word is wider than its box and will break "
                             "inside it ({per:.1f} characters per line): "
                             "\"{text}\"", per=per, text=word[:22]))
                continue
            for ln in m["text"].split("\n"):
                e = self._em(ln)
                if e <= per + _EM_EPS:
                    continue
                tail = e % per
                if _EM_EPS < tail <= self.ORPHAN_EM:
                    out.append(t("The wrapped last line keeps only {tail:.1f} "
                                 "characters ({per:.1f} per line): \"{text}\"",
                                 tail=tail, per=per, text=ln[:22]))
        return out

    def link(self, src, dst, *, gap=0.04, color=None, weight=1.4, dashed=False,
             end_arrow="FILL_ARROW", start_arrow="NONE") -> str:
        """Connect two shapes with a straight line **whose endpoints sit exactly
        on the edges**.

        Computes the point where a line between the centers crosses each edge, so
        even at a diagonal, the endpoints touch the shapes exactly. Use this when
        you don't want to snap to the API's connection sites (the 4 points top,
        bottom, left, right).
        """
        ra = self.rects.get(src) if isinstance(src, str) else src
        rb = self.rects.get(dst) if isinstance(dst, str) else dst
        if ra is None or rb is None:
            raise ValueError(t("link() can only join shapes with known geometry"))
        p1 = self.edge_point(ra, self._center(rb), gap=gap)
        p2 = self.edge_point(rb, self._center(ra), gap=gap)
        return self.line(p1[0], p1[1], p2[0], p2[1], color=color, weight=weight,
                         dashed=dashed, end_arrow=end_arrow,
                         start_arrow=start_arrow, _anchored=True)

    def _box(self, ref):
        rect = self.rects.get(ref) if isinstance(ref, str) else ref
        if rect is None:
            raise ValueError(t("Shape has no recorded geometry: {id}", id=ref))
        return rect[:4]

    def vlink(self, src, dst, *, x=None, color=None, weight=1.25,
              dashed=False, end_arrow="FILL_ARROW",
              start_arrow="NONE") -> str:
        """A vertical arrow from one box's edge to the facing edge of another.

        src / dst are objectIds (or (x, y, w, h) rects); whichever is higher
        is left from its bottom edge, the other entered at its top edge. The
        line runs at `x`, which defaults to the centre of the narrower box —
        so several boxes above one wide band each get their own parallel
        arrow instead of all converging on the band's centre (what connect()
        does). Raises if `x` misses either box, since the arrow would then
        float beside it.
        """
        sx, sy, sw, sh = self._box(src)
        tx, ty, tw, th = self._box(dst)
        if x is None:
            x = sx + sw / 2 if sw <= tw else tx + tw / 2
        for bx, bw in ((sx, sw), (tx, tw)):
            if not bx - 1e-6 <= x <= bx + bw + 1e-6:
                raise ValueError(t(
                    "vlink: x={x:.2f} misses a box spanning {a:.2f}-{b:.2f}; "
                    "the boxes do not overlap horizontally — use elbow() or "
                    "link()", x=x, a=bx, b=bx + bw))
        y1, y2 = (sy + sh, ty) if sy + sh <= ty else (sy, ty + th)
        return self.line(x, y1, x, y2, color=color, weight=weight,
                         dashed=dashed, end_arrow=end_arrow,
                         start_arrow=start_arrow, _anchored=True)

    def hlink(self, src, dst, *, y=None, color=None, weight=1.25,
              dashed=False, end_arrow="FILL_ARROW",
              start_arrow="NONE") -> str:
        """A horizontal arrow from one box's edge to the facing edge of
        another. `y` defaults to the centre of the shorter box. See vlink()."""
        sx, sy, sw, sh = self._box(src)
        tx, ty, tw, th = self._box(dst)
        if y is None:
            y = sy + sh / 2 if sh <= th else ty + th / 2
        for by, bh in ((sy, sh), (ty, th)):
            if not by - 1e-6 <= y <= by + bh + 1e-6:
                raise ValueError(t(
                    "hlink: y={y:.2f} misses a box spanning {a:.2f}-{b:.2f}; "
                    "the boxes do not overlap vertically — use elbow() or "
                    "link()", y=y, a=by, b=by + bh))
        x1, x2 = (sx + sw, tx) if sx + sw <= tx else (sx, tx + tw)
        return self.line(x1, y, x2, y, color=color, weight=weight,
                         dashed=dashed, end_arrow=end_arrow,
                         start_arrow=start_arrow, _anchored=True)

    def elbow(self, src, dst, *, via=None, sy=None, color=None, weight=1.25,
              dashed=False, end_arrow="FILL_ARROW") -> list[str]:
        """A right-angled arrow: out of src's side edge, along to `via` (an x
        between the boxes, default the midpoint of the gap), up or down, then
        into dst's facing side at dst's centre height.

        `sy` picks where it leaves src (default src's centre height); give
        each of several elbows out of one box its own sy so they do not
        overlap. Returns the three segment ids.
        """
        ax, ay, aw, ah = self._box(src)
        bx, by, bw, bh = self._box(dst)
        rightward = ax + aw <= bx
        x1 = ax + aw if rightward else ax
        x2 = bx if rightward else bx + bw
        y1 = ay + ah / 2 if sy is None else sy
        y2 = by + bh / 2
        xm = (x1 + x2) / 2 if via is None else via
        kw = dict(color=color, weight=weight, dashed=dashed)
        return [self.line(x1, y1, xm, y1, _anchored=(True, False), **kw),
                self.line(xm, y1, xm, y2, free=True, **kw),
                self.line(xm, y2, x2, y2, end_arrow=end_arrow,
                          _anchored=(False, True), **kw)]

    def node(self, x, y, w, h, text, *, icon=None, cloud_icon=None,
             asset_icon=None, icon_color=None, icon_size=0.3,
             horizontal=False, size=8, bold=False, fill="#FFFFFF",
             stroke=None, kind="ROUND_RECTANGLE") -> str:
        """A box holding a pictogram and its label. Returns the box's id.

        Pictograms (icon / cloud_icon / asset_icon) have no edge an arrow can
        land on — an arrow aimed at one ends in the air or on its caption.
        Put the picture in a node and join the nodes with vlink() / hlink() /
        elbow(): the arrow then meets a visible edge exactly.

        horizontal=False stacks the picture over the label (a component in an
        architecture diagram); True puts the label to its right (a row in a
        list or a client box).
        """
        if sum(v is not None for v in (icon, cloud_icon, asset_icon)) > 1:
            raise ValueError(t("node: pass only one of icon / cloud_icon / "
                               "asset_icon"))
        oid = self.shape(x, y, w, h, kind=kind, fill=fill,
                         stroke=stroke or self.P.border)
        has_pic = any(v is not None for v in (icon, cloud_icon, asset_icon))
        s = icon_size if has_pic else 0.0
        if horizontal:
            ix, iy = x + 0.08, y + (h - s) / 2
        else:
            ix, iy = x + (w - s) / 2, y + 0.07
        if icon is not None:
            self.icon(icon, ix, iy, s, color=icon_color)
        elif cloud_icon is not None:
            self.cloud_icon(cloud_icon, ix, iy, s, label="")
        elif asset_icon is not None:
            self.asset_icon(asset_icon, ix, iy, s, color=icon_color)
        # The label keeps a thin inset: a node is often narrow, and Slides'
        # default 0.1in a side would wrap a short name like "NoSQL"
        lab = dict(kind="TEXT_BOX", fill=None, stroke=None, size=size,
                   bold=bold, color=self.P.text, valign="MIDDLE",
                   text_margin=0.03)
        if horizontal:
            lx = ix + s + (0.04 if has_pic else 0.0)
            self.shape(lx, y, x + w - lx - 0.04, h, text=text, align="START",
                       **lab)
        else:
            top = iy + s + (0.02 if has_pic else 0.0)
            self.shape(x + 0.03, top, w - 0.06, y + h - top - 0.05, text=text,
                       align="CENTER", line_spacing=110, **lab)
        return oid

    def arrow_shape(self, x, y, w, h, *, fill=None, text=None, **kw) -> str:
        """Thick arrow (for things like a process flow)."""
        return self.shape(x, y, w, h, kind="RIGHT_ARROW",
                          fill=fill or lighten(self.P.primary, 0.75), stroke=None,
                          text=text, **kw)

    # ---- Composite parts ----

    def cards(self, x, y, w, h, items, *, gap=0.22, fill=None, stroke=None,
              title_size=12, body_size=10, accent=None, fit_height=False,
              icons=None, icon_size=0.42):
        """Side-by-side cards. items is a list of (heading, body) pairs. Returns
        the bottom edge y.

        `icons` puts a pictogram (an `illustrations.ICONS` name, or None to
        leave a card bare) above each heading, in the card's accent color. A
        card row with pictograms reads as a picture first; plain text cards are
        the fallback when no pictogram fits.

        Japanese body text wraps between phrases. With `fit_height`, `h` is an
        upper limit: all cards shrink together to what the longest body needs,
        and the returned y is the bottom of the shrunken cards.

        Corners are not rounded (RECTANGLE), because a straight accent bar is
        overlaid at the top edge. A rounded corner and the straight bar's edge
        wouldn't line up and would look uneven.
        """
        n = len(items)
        cw = (w - gap * (n - 1)) / n
        pairs = [(item if isinstance(item, (tuple, list)) else (item, None))
                 for item in items]
        col = cw - 0.28 - TEXT_INSET_X * 2
        # A large heading needs more than the default 0.34in above the body
        head_h = max(0.34, title_size * 1.2 / 72.0 + 0.14)
        icons = list(icons or [])
        if icons and len(icons) != n:
            raise ValueError(t("cards: icons has {got} entries for {n} cards",
                               got=len(icons), n=n))
        icon_h = icon_size + 0.10 if any(icons) else 0.0
        head_top = 0.16 + icon_h
        body_top = head_top + head_h
        pairs = [(head, wrap_phrases(body, col, body_size) if body else body)
                 for head, body in pairs]
        if fit_height:
            need = max((text_height(body, cw - 0.28, body_size, line_spacing=130)
                        for _, body in pairs if body), default=0.0)
            h = min(h, body_top + need + 0.20 if need else body_top + 0.12)
        out = []
        # The consulting format (formats/consulting.json) separates cards by
        # white space and a thin rule on top, not by tinted boxes
        flat = self.style_flag("parts") == "consulting" and fill is None and stroke is None
        for i, (head, body) in enumerate(pairs):
            cx = x + i * (cw + gap)
            if flat:
                out.append(self.shape(cx, y, cw, h, kind="RECTANGLE",
                                      fill=self.P.page, stroke=None))
            else:
                out.append(self.shape(cx, y, cw, h, kind="RECTANGLE",
                                      fill=fill or self.P.surface,
                                      stroke=stroke or self.P.border))
            bar_c = accent[i] if isinstance(accent, (list, tuple)) else (accent or self.P.primary)
            self.shape(cx, y, cw, 0.03 if flat else 0.06, kind="RECTANGLE",
                       fill=bar_c, stroke=None)
            if icons and icons[i]:
                self.icon(icons[i], cx + 0.14, y + 0.18, icon_size, color=bar_c)
            self.label(cx + 0.14, y + head_top, cw - 0.28, head_h, head,
                       size=title_size, bold=True, align="START", color=self.P.text)
            if body:
                # Body text starts right below the heading. Subtracting a fixed
                # 0.7 would nearly crush the body and clip its text when h is small
                self.label(cx + 0.14, y + body_top, cw - 0.28, h - body_top - 0.08, body,
                           size=body_size, align="START",
                           color=self.P.text if flat else self.P.muted,
                           line_spacing=130)
        return y + h        # stacking convention: return the bottom edge y of the drawn area

    def hbars(self, x, y, w, rows, *, row_h=0.46, gap=0.2, label_w=2.4,
              value_w=1.5, max_value=None, colors=None, size=11,
              value_size=12, min_size=7):
        """Horizontal bar chart. rows is a list of (label, value, display string).
        Returns the bottom edge y.

        `size` / `value_size` set the label and value text. Both shrink
        **together for every row** (down to `min_size`) until the longest
        label fits the lines a row holds and the widest value fits on one
        line: rows set at mixed sizes read as a mistake, and a value that
        wraps stacks its digits vertically.

        Use only for values that have a cited source.
        """
        if not rows:
            raise ValueError(t("hbars: rows is empty"))
        mx = max_value if max_value is not None else max(r[1] for r in rows)
        if mx <= 0:
            mx = 1.0  # when every row is 0, draw only an empty track (avoids division by zero)
        track_x = x + label_w
        track_w = w - label_w - value_w
        inner = 2 * self.TEXT_INSET_X

        def fits_label(sz):
            lines = max(1, int(row_h * 72 / (sz * self.LINE_EM * 1.0)))
            per = (label_w - 0.12 - inner) * 72 / sz
            return all(sum(_line_count(self._em(ln), per)
                           for ln in str(r[0]).split("\n")) <= lines
                       for r in rows)

        def fits_value(sz):
            per = (value_w - 0.12 - inner) * 72 / sz
            return all(self._em(str(r[2])) <= per + _EM_EPS for r in rows)

        while size > min_size and not fits_label(size):
            size -= 0.5
        while value_size > min_size and not fits_value(value_size):
            value_size -= 0.5
        for i, (name, value, caption) in enumerate(rows):
            ry = y + i * (row_h + gap)
            self.label(x, ry, label_w - 0.12, row_h, name, size=size,
                       align="START", valign="MIDDLE", color=self.P.text)
            self.shape(track_x, ry + row_h * 0.18, track_w, row_h * 0.64,
                       kind="ROUND_RECTANGLE", fill=lighten(self.P.primary, 0.9), stroke=None)
            ratio = max(0.02, value / mx)
            fill = (colors[i] if colors else self.P.primary)
            self.shape(track_x, ry + row_h * 0.18, track_w * ratio, row_h * 0.64,
                       kind="ROUND_RECTANGLE", fill=fill, stroke=None)
            self.label(track_x + track_w + 0.12, ry, value_w - 0.12, row_h, caption,
                       size=value_size, bold=True, align="START", valign="MIDDLE",
                       color=fill)
        return y + len(rows) * (row_h + gap) - gap

    def metric(self, x, y, w, h, value, caption, *, color=None, value_size=26,
               caption_size=10):
        """A large value plus caption. Returns the bottom edge y. Use only for values that have a cited source."""
        c = color or self.P.primary
        self.shape(x, y, w, h, kind="ROUND_RECTANGLE",
                   fill=lighten(c, 0.9), stroke=lighten(c, 0.55))
        # Shrink the value when the box is short. A fixed size would collide with the caption
        vh = h * 0.52
        vs = min(value_size, vh * 72.0 / self.VALUE_EM)
        self.label(x + 0.1, y + 0.08, w - 0.2, vh, value, size=vs,
                   bold=True, align="CENTER", valign="MIDDLE", color=c)
        self.label(x + 0.1, y + 0.10 + vh, w - 0.2, h - vh - 0.16, caption,
                   size=caption_size, align="CENTER", valign="TOP", color=self.P.muted,
                   line_spacing=120)
        return y + h

    def flow(self, x, y, w, h, steps, *, gap=0.34, fill=None, color=None, size=11):
        """Left-to-right process flow. steps is a list of strings. Returns the bottom edge y."""
        n = len(steps)
        bw = (w - gap * (n - 1)) / n
        for i, s in enumerate(steps):
            bx = x + i * (bw + gap)
            self.shape(bx, y, bw, h, kind="ROUND_RECTANGLE",
                       fill=fill or self.P.surface, stroke=self.P.border,
                       text=s, size=size, color=color or self.P.text, bold=True,
                       line_spacing=115)
            if i < n - 1:
                cy = y + h / 2
                self.arrow(bx + bw + 0.06, cy, bx + bw + gap - 0.06, cy,
                           color=self.P.primary, weight=1.5, _anchored=True)
        return y + h
