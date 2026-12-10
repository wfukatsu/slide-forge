#!/usr/bin/env python3
"""Parts for the consulting format (references/consulting-format.md).

What the public consulting decks we studied draw on nearly every data page,
and the generic parts could not:

- **Page furniture** -- `tracker` (the section name above the title),
  `sticker` (a boxed tag such as "ILLUSTRATIVE" or "PRE-POLICY VIEW"),
  `title_rule` (the rule under the title) and `chrome`, which places all of
  them where the template's "chrome" block says.
- **Chart header** -- `chart_header`: the metric and its unit, written once
  above the chart, so value labels can carry bare numbers.
- **Analysis exhibits** -- `heatmap` (cells shaded by level, with column
  and row groups), `table_bars` (a dense table whose rows end in a stacked
  bar and a total; shape-drawn, so rows can be 0.2in where a Slides table
  cannot go below ~0.28in), `bubble_matrix` (bubble area proportional to the
  value), `badge` and `delta_arrow` (the "-36%" and "2.4x" call-outs).
- **Primitives** -- `note_box`, `note_text` and `note_rule` (spec types
  `box`, `text`, `rule`), so a spec can add the small
  annotation a part does not draw. They go through `shape` / `label` /
  `line`, so every audit (bounds, overlap, text fit) still measures them.

Every part follows the codebase convention: coordinates in inches, and the
return value is the bottom y of what it drew. Colour comes from the palette:
one hue from dark to light (`Palette.sequential`) plus `Palette.highlight`
for the single focal item.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
from _text import em  # noqa: E402
from colors import lighten, readable_on  # noqa: E402

register({
    "chart_header: metric is empty": "chart_header: metric が空です",
    "sticker: text is empty": "sticker: text が空です",
    "tracker: text is empty": "tracker: text が空です",
    "heatmap: rows is empty": "heatmap: rows が空です",
    "heatmap: row '{label}' has {n} cells but there are {cols} columns":
        "heatmap: 行 '{label}' のセルは {n} 個ですが、列は {cols} 個です",
    "heatmap: unknown level '{value}' in row '{label}' (known: {known})":
        "heatmap: 行 '{label}' に未定義の水準 '{value}' があります（定義: {known}）",
    "heatmap: column groups span {n} columns but there are {cols}":
        "heatmap: 列グループの合計は {n} 列ですが、列は {cols} 個です",
    "heatmap: row groups span {n} rows but there are {rows}":
        "heatmap: 行グループの合計は {n} 行ですが、行は {rows} 個です",
    "heatmap: {cols} columns do not fit in {w:.2f}in (each needs 0.35in)":
        "heatmap: {cols} 列が {w:.2f}in に収まりません（1 列 0.35in 必要）",
    "table_bars: rows is empty": "table_bars: rows が空です",
    "table_bars: row '{label}' has {n} values but there are {s} series":
        "table_bars: 行 '{label}' の値は {n} 個ですが、系列は {s} 個です",
    "table_bars: a value is negative in row '{label}'":
        "table_bars: 行 '{label}' に負の値があります",
    "table_bars: {n} rows of {h:.2f}in run past the page bottom ({bottom:.2f}in)":
        "table_bars: {n} 行 × {h:.2f}in がページ下端を越えます（{bottom:.2f}in）",
    "bubble_matrix: rows is empty": "bubble_matrix: rows が空です",
    "bubble_matrix: row '{label}' has {n} values but there are {cols} columns":
        "bubble_matrix: 行 '{label}' の値は {n} 個ですが、列は {cols} 個です",
    "bubble_matrix: a value is negative in row '{label}'":
        "bubble_matrix: 行 '{label}' に負の値があります",
    "delta_arrow: y1 and y2 are the same point":
        "delta_arrow: y1 と y2 が同じ位置です",
    "rule: a rule needs two different points": "rule: 線には異なる 2 点が必要です",
    "box: w and h must be positive": "box: w と h は正の値である必要があります",
})

# Default levels for a heatmap: many / some / none. A level's shade is its
# point on the palette's single-hue scale (0 = darkest, 1 = palest)
DEFAULT_LEVELS = [
    {"key": "M", "shade": 0.0},
    {"key": "S", "shade": 0.5},
    {"key": "-", "shade": None},
]


def _w(text: str, size: float) -> float:
    """Rough width of one line of text in inches (em counts CJK as 1)."""
    return em(str(text)) * size / 72.0


def _fmt(v) -> str:
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.1f}"
    return f"{int(round(v)):,}"


class ConsultingMixin:
    """Mixin that adds the consulting-format parts to `Canvas`."""

    # ---- Page furniture ----

    def _chrome_cfg(self) -> dict:
        return dict((getattr(self, "_chrome", None) or {}))

    def tracker(self, x, y, w, text, *, size=9, color=None) -> float:
        """The section name above the action title ("DEMAND BASELINE").

        Upper case, bold, in the accent of the template's chrome block.
        Tells a reader who opens the deck in the middle where they are.
        Returns the bottom y.
        """
        if not text or not str(text).strip():
            raise ValueError(t("tracker: text is empty"))
        h = size * 1.5 / 72
        self.label(x, y, w, h, str(text).upper(), size=size, bold=True,
                   color=color or self.P.label, valign="MIDDLE")
        return y + h

    def sticker(self, x, y, text, *, w=None, size=8, align="END",
                color=None) -> float:
        """A boxed tag: "ILLUSTRATIVE", "PRE-POLICY VIEW", "2030, SOCIETAL".

        `x` is the right edge when `align` is "END" (the usual top-right
        corner), the left edge otherwise. Says how to read the page — an
        estimate, a scenario, a cut of the data — without a sentence.
        Returns the bottom y.
        """
        if not text or not str(text).strip():
            raise ValueError(t("sticker: text is empty"))
        label = str(text).upper()
        bw = w or (_w(label, size) + 0.28)
        h = size * 1.9 / 72
        bx = x - bw if align == "END" else x
        c = color or self.P.muted
        self.shape(bx, y, bw, h, kind="RECTANGLE", fill=None, stroke=c,
                   stroke_weight=0.75, text=label, size=size, color=c,
                   align="CENTER", valign="MIDDLE", text_margin=0.04)
        return y + h

    def title_rule(self, y, *, x=None, w=None, color=None,
                   weight=1.0) -> float:
        """The rule that closes the title block. Returns y."""
        x0 = 0.5 if x is None else x
        w0 = (self.page_w - 2 * x0) if w is None else w
        self.line(x0, y, x0 + w0, y, color=color or self.P.primary,
                  weight=weight, free=True)
        return y

    def chrome(self, *, tracker=None, sticker=None, rule=True) -> None:
        """Draw the page furniture where the template's "chrome" block puts it.

        Called for every content page of a consulting deck (a spec slide's
        "tracker" / "sticker" keys arrive here), so the furniture sits in the
        same place on every page. A template without a chrome block falls
        back to the 10in-wide page's defaults.
        """
        cfg = self._chrome_cfg()
        tr = cfg.get("tracker") or {"x": 0.5, "y": 0.18, "w": 7.0, "size": 9}
        st = cfg.get("sticker") or {"x": 9.5, "y": 0.2, "size": 8}
        ru = cfg.get("rule") or {"y": 1.28, "x": 0.5, "w": 9.0, "weight": 1.0}
        if tracker:
            self.tracker(tr["x"], tr["y"], tr.get("w", 7.0), tracker,
                         size=tr.get("size", 9), color=tr.get("color"))
        if sticker:
            self.sticker(st["x"], st["y"], sticker, size=st.get("size", 8))
        if rule and ru:
            self.title_rule(ru["y"], x=ru.get("x"), w=ru.get("w"),
                            color=ru.get("color"), weight=ru.get("weight", 1.0))

    # ---- Chart header ----

    def chart_header(self, x, y, w, metric, unit=None, *, size=9.5,
                     rule=False) -> float:
        """The metric and its unit, written once above a chart.

        "U.K. end-use electricity demand, 2010–30" over "TWh". With the unit
        here, value labels carry bare numbers (pass the chart no `unit`).
        Returns the bottom y.
        """
        if not metric or not str(metric).strip():
            raise ValueError(t("chart_header: metric is empty"))
        h1 = size * 1.45 / 72
        self.label(x, y, w, h1, str(metric), size=size, bold=True,
                   color=self.P.text, valign="BOTTOM")
        bottom = y + h1
        if unit:
            h2 = (size - 1) * 1.45 / 72
            self.label(x, bottom, w, h2, str(unit), size=size - 1,
                       color=self.P.muted, valign="TOP")
            bottom += h2
        if rule:
            self.line(x, bottom + 0.03, x + w, bottom + 0.03,
                      color=self.P.border, weight=0.75, free=True)
            bottom += 0.03
        return bottom

    # ---- Call-outs ----

    def badge(self, x, y, text, *, w=None, h=0.22, size=8.5, fill=None,
              color=None) -> float:
        """A pill holding a delta or a ratio ("-36%", "2.4x", "CAGR 1.4%").

        (x, y) is the top-left corner. Filled with the highlight colour by
        default: a badge marks the number the page is about. Returns the
        bottom y.
        """
        bw = w or (_w(text, size) + 0.24)
        f = fill or self.P.highlight
        self.shape(x, y, bw, h, kind="ROUND_RECTANGLE", fill=f, stroke=None,
                   text=str(text), size=size, bold=True,
                   color=color or readable_on(f), text_margin=0.03)
        return y + h

    def delta_arrow(self, x, y1, y2, text=None, *, color=None, size=8.5,
                    side="right") -> float:
        """A vertical arrow from y1 to y2 with an optional badge beside it.

        Draws the gap between two bars ("-36%" from the baseline to the
        full-potential bar). `side` puts the badge right or left of the
        arrow. Returns the lower y of the two.
        """
        if abs(y2 - y1) < 1e-6:
            raise ValueError(t("delta_arrow: y1 and y2 are the same point"))
        c = color or self.P.primary
        self.line(x, y1, x, y2, color=c, weight=1.25, end_arrow="FILL_ARROW",
                  free=True)
        if text:
            bw = _w(text, size) + 0.24
            mid = (y1 + y2) / 2 - 0.11
            bx = x + 0.06 if side == "right" else x - 0.06 - bw
            self.badge(bx, mid, text, w=bw, size=size)
        return max(y1, y2)

    # ---- Heatmap ----

    def heatmap(self, x, y, w, columns, rows, *, levels=None,
                column_groups=None, row_groups=None, label_w=None,
                group_w=None, row_h=0.3, header_h=0.42, size=8,
                header_size=7.5, cell_text=True, legend=None,
                extra=None, extra_w=0.8, extra_header=None) -> float:
        """Cells shaded by level, with column and row groups.

        `rows` is `[label, [cell, ...]]`; a cell is a level key ("M", "S",
        "-" by default). `levels` is `[{"key", "shade", "label"}]` where
        `shade` is the point on the palette's single-hue scale, 0 darkest to 1
        palest (None = no fill). Shading
        is one hue, so the matrix reads in black and white; `cell_text`
        prints the key in the cell as well.

        `column_groups` is `[[label, span], ...]` over the columns ("
        Attractiveness" over six of them), `row_groups` the same down the
        rows ("Residential" over three). `extra` is an optional numeric
        column right after the row labels (the "2030 impact, TWh" column),
        `extra_header` its heading. `legend` is a list of the level keys to
        explain, drawn under the matrix from each level's "label".
        Returns the bottom y.
        """
        if not rows:
            raise ValueError(t("heatmap: rows is empty"))
        lv = {str(d["key"]): d for d in (levels or DEFAULT_LEVELS)}
        ncol = len(columns)
        for label, cells in rows:
            if len(cells) != ncol:
                raise ValueError(t(
                    "heatmap: row '{label}' has {n} cells but there are {cols} "
                    "columns", label=label, n=len(cells), cols=ncol))
            for c in cells:
                if str(c) not in lv:
                    raise ValueError(t(
                        "heatmap: unknown level '{value}' in row '{label}' "
                        "(known: {known})", value=c, label=label,
                        known=", ".join(lv)))
        if column_groups and sum(int(s) for _, s in column_groups) != ncol:
            raise ValueError(t(
                "heatmap: column groups span {n} columns but there are {cols}",
                n=sum(int(s) for _, s in column_groups), cols=ncol))
        if row_groups and sum(int(s) for _, s in row_groups) != len(rows):
            raise ValueError(t(
                "heatmap: row groups span {n} rows but there are {rows}",
                n=sum(int(s) for _, s in row_groups), rows=len(rows)))
        gw = (group_w if group_w is not None else 1.0) if row_groups else 0.0
        lw = label_w if label_w is not None else min(2.2, w * 0.24)
        ew = extra_w if extra is not None else 0.0
        grid_x = x + gw + lw + ew
        grid_w = w - gw - lw - ew
        cw = grid_w / ncol
        if cw < 0.35:
            raise ValueError(t(
                "heatmap: {cols} columns do not fit in {w:.2f}in (each needs "
                "0.35in)", cols=ncol, w=grid_w))
        gap = 0.025
        top = y
        if column_groups:
            gh = 0.24
            cx = grid_x
            for label, span in column_groups:
                span_w = cw * int(span)
                self.shape(cx + gap, top, span_w - 2 * gap, gh, fill=self.P.primary,
                           stroke=None, text=str(label), size=header_size + 0.5,
                           bold=True, color=readable_on(self.P.primary),
                           text_margin=0.03)
                cx += span_w
            top += gh + gap
        # Column headings
        for j, col in enumerate(columns):
            self.shape(grid_x + j * cw + gap, top, cw - 2 * gap, header_h,
                       fill=lighten(self.P.primary, 0.88), stroke=None,
                       text=str(col), size=header_size, color=self.P.text,
                       text_margin=0.03)
        if extra is not None and extra_header:
            self.label(x + gw + lw, top, ew - 0.06, header_h, str(extra_header),
                       size=header_size, bold=True, align="END",
                       valign="BOTTOM", color=self.P.text)
        top += header_h + gap
        # Rows
        ex_max = max((abs(v) for v in (extra or []) if v is not None),
                     default=0) or 1
        for i, (label, cells) in enumerate(rows):
            ry = top + i * row_h
            self.label(x + gw, ry, lw - 0.06, row_h - gap, str(label),
                       size=size, color=self.P.text, valign="MIDDLE")
            if extra is not None and i < len(extra) and extra[i] is not None:
                v = extra[i]
                bar_w = (ew - 0.42) * abs(v) / ex_max
                bx = x + gw + lw
                self.shape(bx, ry + row_h * 0.3, max(bar_w, 0.02),
                           row_h * 0.4, fill=self.P.primary, stroke=None)
                self.label(bx + max(bar_w, 0.02) + 0.02, ry, 0.42, row_h - gap,
                           _fmt(v), size=size - 0.5, color=self.P.text,
                           valign="MIDDLE")
            for j, c in enumerate(cells):
                d = lv[str(c)]
                shade = d.get("shade")
                fill = (self.P.shade(shade) if shade is not None
                        else self.P.surfaceAlt)
                txt = (str(c) if cell_text and shade is not None else None)
                self.shape(grid_x + j * cw + gap, ry, cw - 2 * gap,
                           row_h - gap, fill=fill, stroke=None, text=txt,
                           size=size, bold=True, color=readable_on(fill),
                           text_margin=0.02)
        bottom = top + len(rows) * row_h
        if row_groups:
            gy = top
            for label, span in row_groups:
                gh = row_h * int(span)
                self.shape(x, gy, gw - 0.06, gh - gap,
                           fill=lighten(self.P.primary, 0.92), stroke=None,
                           text=str(label), size=size, bold=True,
                           color=self.P.text, align="START", text_margin=0.06)
                gy += gh
                # A hairline between groups
                if gy < bottom - 1e-6:
                    self.line(x, gy - gap / 2, x + w, gy - gap / 2,
                              color=self.P.border, weight=0.5, dashed=True,
                              free=True)
        if legend:
            ly = bottom + 0.08
            lx = grid_x
            for key in legend:
                d = lv.get(str(key))
                if not d or not d.get("label"):
                    continue
                shade = d.get("shade")
                fill = (self.P.shade(shade) if shade is not None
                        else self.P.surfaceAlt)
                self.shape(lx, ly + 0.03, 0.14, 0.14, fill=fill,
                           stroke=self.P.border if shade is None else None)
                tw = _w(d["label"], size - 0.5) + 0.25
                self.label(lx + 0.18, ly, tw, 0.2, d["label"], size=size - 0.5,
                           color=self.P.text, valign="MIDDLE")
                lx += 0.18 + tw + 0.15
            bottom = ly + 0.2
        return bottom

    # ---- Dense table with stacked bars ----

    def table_bars(self, x, y, w, rows, *, series=None, headers=None,
                   group_w=1.4, label_w=None, bar_w=None, row_h=0.21,
                   size=7.5, header_size=7.5, totals=True, max_value=None,
                   colors=None, legend=True, segment_labels=True,
                   values_header=None) -> float:
        """A dense table whose rows end in a stacked bar and its total.

        `rows` is `[group, label, [values...]]`; a group prints once, on the
        first row it appears in, with a rule above each new group. `series`
        names the stacked segments (one colour each, darkest first);
        `headers` is `[group heading, label heading]`. Drawn with shapes,
        not a Slides table, so a row can be 0.2in tall (a native table row
        cannot go below ~0.28in) — 14 rows fit on one page.

        With one series and `totals=False` it is a plain dense list with a
        bar per row. Returns the bottom y.
        """
        if not rows:
            raise ValueError(t("table_bars: rows is empty"))
        ns = len(series or []) or len(rows[0][2])
        for g, label, vals in rows:
            if len(vals) != ns:
                raise ValueError(t(
                    "table_bars: row '{label}' has {n} values but there are "
                    "{s} series", label=label, n=len(vals), s=ns))
            if any(v < 0 for v in vals):
                raise ValueError(t("table_bars: a value is negative in row "
                                   "'{label}'", label=label))
        cols = list(colors) if colors else self.P.sequential(ns)
        top = y
        if legend and series and ns > 1:
            lx = x + group_w
            for name, c in zip(series, cols):
                self.shape(lx, top + 0.04, 0.12, 0.12, fill=c, stroke=None)
                tw = _w(name, size) + 0.2
                self.label(lx + 0.16, top, tw, 0.2, str(name), size=size,
                           color=self.P.text, valign="MIDDLE")
                lx += 0.16 + tw + 0.18
            top += 0.26
        has_groups = any(str(g).strip() for g, _, _ in rows)
        gw = group_w if has_groups else 0.0
        tot_w = 0.42 if totals else 0.0
        bw = bar_w if bar_w is not None else min(3.2, (w - gw) * 0.42)
        lw = label_w if label_w is not None else (w - gw - bw - tot_w - 0.1)
        bx = x + gw + lw + 0.1
        if headers or values_header:
            hh = 0.22
            hs = list(headers or [])
            if has_groups and hs:
                self.label(x, top, gw - 0.05, hh, str(hs[0]), size=header_size,
                           bold=True, color=self.P.muted, valign="BOTTOM")
            if len(hs) > 1:
                self.label(x + gw, top, lw, hh, str(hs[1]), size=header_size,
                           bold=True, color=self.P.muted, valign="BOTTOM")
            if values_header:
                self.label(bx, top, bw + tot_w, hh, str(values_header),
                           size=header_size, bold=True, color=self.P.muted,
                           valign="BOTTOM")
            top += hh + 0.03
            self.line(x, top, x + w, top, color=self.P.border, weight=0.75,
                      free=True)
            top += 0.03
        sums = [sum(v) for _, _, v in rows]
        mx = max_value if max_value is not None else (max(sums) or 1)
        page_bottom = getattr(self, "page_h", 5.625)
        if top + len(rows) * row_h > page_bottom:
            raise ValueError(t(
                "table_bars: {n} rows of {h:.2f}in run past the page bottom "
                "({bottom:.2f}in)", n=len(rows), h=row_h, bottom=page_bottom))
        prev = None
        for i, (g, label, vals) in enumerate(rows):
            ry = top + i * row_h
            g = str(g or "")
            if has_groups and g and g != prev:
                if prev is not None:
                    self.line(x, ry, x + w, ry, color=self.P.border,
                              weight=0.5, free=True)
                # The group label may run over the rows it heads
                # (the next rows repeating the group, or leaving it blank)
                span = 1
                while (i + span < len(rows)
                       and str(rows[i + span][0] or "") in ("", g)):
                    span += 1
                self.label(x, ry, gw - 0.08, row_h * span, g, size=size,
                           bold=True, color=self.P.primary, valign="MIDDLE")
                prev = g
            self.label(x + gw, ry, lw, row_h, str(label), size=size,
                       color=self.P.text, valign="MIDDLE", text_fit="shrink")
            cx = bx
            for v, c in zip(vals, cols):
                sw = bw * v / mx
                if sw <= 0:
                    continue
                txt = None
                if segment_labels and ns > 1 and sw >= _w(_fmt(v), size - 1) + 0.06:
                    txt = _fmt(v)
                self.shape(cx, ry + row_h * 0.12, sw, row_h * 0.76, fill=c,
                           stroke=None, text=txt, size=size - 1,
                           color=readable_on(c), text_margin=0.0)
                cx += sw
            if totals:
                self.label(cx + 0.04, ry, tot_w, row_h, _fmt(sum(vals)),
                           size=size, bold=True, color=self.P.text,
                           valign="MIDDLE")
        return top + len(rows) * row_h

    # ---- Bubble matrix ----

    def bubble_matrix(self, x, y, w, h, columns, rows, *, label_w=1.5,
                      header_h=0.3, size=9, max_d=None, highlight=None,
                      show_values=True, color=None) -> float:
        """Bubbles whose **area** is proportional to the value.

        `rows` is `[label, [values...]]` or `[label, sublabel, [values...]]`
        (the sublabel is the row's n, say). `highlight` is a column index
        shaded behind (the stage the page is about). Zero prints a muted
        "0" with no bubble. Returns the bottom y.
        """
        if not rows:
            raise ValueError(t("bubble_matrix: rows is empty"))
        norm = []
        for r in rows:
            if len(r) == 3:
                label, sub, vals = r
            else:
                (label, vals), sub = r, None
            if len(vals) != len(columns):
                raise ValueError(t(
                    "bubble_matrix: row '{label}' has {n} values but there "
                    "are {cols} columns", label=label, n=len(vals),
                    cols=len(columns)))
            if any(v < 0 for v in vals):
                raise ValueError(t("bubble_matrix: a value is negative in row "
                                   "'{label}'", label=label))
            norm.append((label, sub, vals))
        ncol = len(columns)
        cw = (w - label_w) / ncol
        rh = (h - header_h) / len(norm)
        d_max = max_d if max_d is not None else min(cw * 0.62, rh * 0.9)
        v_max = max((v for _, _, vals in norm for v in vals), default=0) or 1
        c = color or self.P.primary
        gx = x + label_w
        if highlight is not None:
            self.shape(gx + highlight * cw, y, cw, h, fill=lighten(c, 0.92),
                       stroke=None)
        for j, col in enumerate(columns):
            self.label(gx + j * cw, y, cw, header_h, str(col), size=size,
                       bold=True, color=self.P.primary, align="CENTER",
                       valign="BOTTOM")
        top = y + header_h
        for i, (label, sub, vals) in enumerate(norm):
            ry = top + i * rh
            if i:
                self.line(x, ry, x + w, ry, color=self.P.border, weight=0.5,
                          free=True)
            if sub:
                lh = size * 1.45 / 72
                mid = ry + rh / 2
                self.label(x, mid - lh, label_w - 0.08, lh, str(label),
                           size=size, bold=True, color=self.P.text,
                           valign="BOTTOM")
                self.label(x, mid, label_w - 0.08, lh, str(sub),
                           size=size - 1, color=self.P.muted, valign="TOP")
            else:
                self.label(x, ry, label_w - 0.08, rh, str(label), size=size,
                           bold=True, color=self.P.text, valign="MIDDLE")
            for j, v in enumerate(vals):
                cx = gx + j * cw + cw / 2
                cy = ry + rh / 2
                if v <= 0:
                    self.label(cx - 0.2, cy - 0.12, 0.4, 0.24, "0",
                               size=size - 0.5, color=self.P.muted,
                               align="CENTER", valign="MIDDLE")
                    continue
                d = d_max * math.sqrt(v / v_max)
                d = max(d, 0.1)
                self.shape(cx - d / 2 - 0.12, cy - d / 2, d, d, kind="ELLIPSE",
                           fill=c, stroke=None)
                if show_values:
                    self.label(cx + d / 2 - 0.08, cy - 0.12, 0.45, 0.24,
                               _fmt(v), size=size, bold=True,
                               color=self.P.text, valign="MIDDLE")
        return y + h

    # ---- Primitives for a spec ----

    def note_box(self, x, y, w, h, *, text=None, fill=None, stroke=None,
            kind="RECTANGLE", size=9, bold=False, color=None, align="CENTER",
            valign="MIDDLE", dash="SOLID", stroke_weight=1.0) -> float:
        """A rectangle (or any Slides shape kind) with optional text.

        For the annotation no part draws: a callout box, a bracket label, a
        shaded band. Measured by every audit like any other shape. Fill and
        stroke take "#RRGGBB" or a palette name ("primary", "highlight",
        "muted", "surface", "border"). Returns the bottom y.
        """
        if w <= 0 or h <= 0:
            raise ValueError(t("box: w and h must be positive"))
        f = self._pal(fill)
        s = self._pal(stroke)
        self.shape(x, y, w, h, kind=kind, fill=f, stroke=s, text=text,
                   size=size, bold=bold,
                   color=self._pal(color) or (readable_on(f) if f else self.P.text),
                   align=align, valign=valign, dash=dash,
                   stroke_weight=stroke_weight)
        return y + h

    def note_text(self, x, y, w, h, text, *, size=9, bold=False, color=None,
             align="START", valign="TOP", font=None) -> float:
        """Free text at a position. Returns the bottom y. font names a face
        (a design-system specimen shows each face in itself); default is the
        deck's figure face."""
        self.label(x, y, w, h, str(text), size=size, bold=bold,
                   color=self._pal(color) or self.P.text, align=align,
                   valign=valign, font=font)
        return y + h

    def note_rule(self, x1, y1, x2, y2, *, color=None, weight=1.0, dashed=False,
             arrow=False) -> float:
        """A free line: a divider, a reference line, a bracket arm.

        `arrow` puts an arrowhead on the second point. Returns the lower y.
        """
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            raise ValueError(t("rule: a rule needs two different points"))
        self.line(x1, y1, x2, y2, color=self._pal(color) or self.P.border,
                  weight=weight, dashed=dashed,
                  end_arrow="FILL_ARROW" if arrow else "NONE", free=True)
        return max(y1, y2)

    def _pal(self, value):
        """A palette name or a hex colour -> hex (None stays None)."""
        if value is None:
            return None
        names = {
            "primary": self.P.primary, "highlight": self.P.highlight,
            "muted": self.P.muted, "surface": self.P.surface,
            "border": self.P.border, "text": self.P.text,
            "page": self.P.page, "white": self.P.white,
        }
        return names.get(str(value), value)
