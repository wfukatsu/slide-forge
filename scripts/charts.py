#!/usr/bin/env python3
"""Mixin that draws tables and charts (mix into `diagrams.Canvas`).

    d = Canvas(deck, slide_id, template)
    d.table(0.5, 1.2, 9.0, ["Item", "Before", "Proposed"],
            [["Build time", "6 months", "2 months"], ["Ops effort", "3 person-months", "0.5 person-months"]])
    d.vbars(0.5, 1.2, 6.0, 3.2, [("2023", 120), ("2024", 210), ("2025", 380)])
    d.vbars_grouped(0.5, 1.2, 9.0, 3.4, ["Q1", "Q2"],
                    [("Before", [40, 42]), ("Proposed", [18, 12])])
    d.linechart(0.5, 1.2, 9.0, 3.2, ["Jan", "Feb", "Mar"],
                [("Response time", [320, 180, 90])], unit="ms")
    d.pie(0.7, 1.3, 2.8, [("Migrated", 62), ("In progress", 23), ("Not started", 15)])

Design commitments (aligned with general data-visualization principles):

- **A bar chart's baseline is always zero.** Negative values or axes that
  don't start at zero are rejected (they exaggerate change). Only a line
  chart's `y_min` can be moved.
- **Series colors follow the fixed order of `Palette.series()`** (primary →
  success → info → danger → dark yellow. A CVD-verified order; see
  colors.py for details). Never reorder or cycle them. Color follows the
  series (= the entity), never rank or magnitude. A single-series bar is a
  solid primary color.
- **Text is drawn in body colors (text / muted).** Series identity is
  carried by the adjacent color swatch.
- **Axes and gridlines stay understated** (border color, dashed). Numbers
  are labeled selectively, directly on the data.
- Tables are native Slides tables (editable afterward). Charts are drawn as
  shapes, so `audit_*` self-checks and `--dry-run` work on them as-is. Only
  pie charts are pasted as SVG → PNG (the Slides API has no pie-slice
  primitive).

Coordinates are in inches. Like other components, the return value is the
y coordinate of the bottom edge of the drawn area.
"""
from __future__ import annotations

import hashlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _auth  # noqa: E402
from _i18n import t, register  # noqa: E402
from colors import contrast_ratio, lighten, readable_on  # noqa: E402
from _text import LINE_EM, min_table_row_h, wrapped_lines  # noqa: E402
from icons import _try_cairosvg, _try_cli  # noqa: E402

register({
    "linechart: every value is empty": "linechart: 値がすべて空です",
    "rows[{i}] has {n} columns but headers has {ncols}":
        "rows[{i}] の列数 {n} が見出しの {ncols} と合いません",
    "col_widths length does not match headers":
        "col_widths の要素数が headers と合いません",
    "aligns length does not match headers": "aligns の要素数が headers と合いません",
    "table {head}": "表 {head}",
    "combochart needs non-negative values with a positive maximum "
    "(series \"{name}\")":
        "combochart の値は 0 以上で、最大値が正である必要があります（系列「{name}」）",
    "h={h} leaves no room for the plot area (use at least 0.94in)":
        "h={h} ではプロット領域が確保できません（0.94in 以上に）",
    "vbars cannot take negative values (the baseline is fixed at zero)":
        "vbars は負値を扱えません（基線ゼロ固定）",
    "series \"{name}\" has {n} values but categories has {ncat}":
        "系列「{name}」の値が {n} 個で、categories の {ncat} と合いません",
    "vbars_grouped cannot take negative values (the baseline is fixed at zero)":
        "vbars_grouped は負値を扱えません（基線ゼロ固定）",
    "h={h} leaves no room for the plot area":
        "h={h} ではプロット領域が確保できません",
    "vbars_stacked cannot take negative values (the baseline is fixed at zero)":
        "vbars_stacked は負値を扱えません（基線ゼロ固定）",
    "  warn: the legend does not fit in {w:.1f}in (needs {need:.1f}in). "
    "Shorten the series names":
        "  warn: 凡例が幅 {w:.1f}in に収まっていません"
        "（必要 {need:.1f}in）。系列名を短くしてください",
    "series \"{name}\" has {n} values but labels has {npt}":
        "系列「{name}」の値が {n} 個で、labels の {npt} と合いません",
    "y_max ({mx}) must be greater than y_min ({mn})":
        "y_max({mx}) は y_min({mn}) より大きい必要があります",
    "w={w} h={h} leaves no room for the plot area":
        "w={w} h={h} ではプロット領域が確保できません",
    "pie needs positive values with a positive sum":
        "pie の値は正の数の合計が必要です",
    "  warn: {n} slices is too many for a pie chart. "
    "Fold them into \"other\" or consider a bar chart":
        "  warn: 円グラフに {n} 系列は多すぎます。"
        "「その他」に畳むか棒グラフを検討してください",
    "Failed to rasterize the pie chart. "
    "Run pip install cairosvg (or brew install librsvg)":
        "円グラフのラスタライズに失敗しました。"
        "pip install cairosvg（または brew install librsvg）を実行してください",
    "pareto takes 3 to 10 items, got {n}. Fold the tail into \"other\"":
        "pareto の項目は 3〜10 個です（{n} 個が渡されました）。"
        "下位は「その他」に畳んでください",
    "pareto needs positive values (item '{name}' is {v})":
        "pareto の値は正の数です（項目「{name}」が {v}）",
})

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "cache", "charts")


def _fmt(v) -> str:
    """Default number display: integers get thousands separators, floats get 1 decimal place."""
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.1f}"
    return f"{int(v):,}"


def _nice_ceil(v: float) -> float:
    """Round up to a "nice" number for use as an axis maximum (1 / 2 / 2.5 / 5 × 10^k)."""
    if v <= 0:
        return 1.0
    exp = math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        n = m * (10 ** exp)
        if v <= n * (1 + 1e-9):
            return n
    return 10.0 ** (exp + 1)


def _series_pairs(series) -> list[tuple[str, list]]:
    """Normalize into [(name, [values, ...]), ...]. Also accepts lists sourced from JSON."""
    out = []
    for s in series:
        if isinstance(s, dict):
            out.append((s["name"], list(s["values"])))
        else:
            name, values = s
            out.append((str(name), list(values)))
    return out


class ChartMixin:
    """Mixin that adds tables and charts to `Canvas`."""

    # ---- Tables (native Slides tables) ----

    # A table cell's built-in horizontal inner padding, narrower than the
    # TEXT_INSET_X of a shape. Measured: text set flush to the cell border by
    # a -0.05in indent. Slides exposes no field for it (see _auth.indent_style)
    CELL_INSET_X = 0.05

    def table(self, x, y, w, headers, rows, *, col_widths=None, row_h=0.34,
              header_h=0.38, size=10, header_size=None, aligns=None,
              header_fill=None, zebra=True, border=None,
              text_margin=None) -> float:
        """Draw a table and return the bottom y. headers are column headers, rows is a list of rows.

        - `col_widths` are column-width ratios (e.g. `[2, 1, 1]`). Omit for equal widths
        - `aligns` is the alignment per column ("START" / "CENTER" / "END").
          Omit for START on column 1, CENTER on the rest
        - `zebra` shades even rows lightly (avoids misreading when there are many rows)
        - Cells are native Slides tables, so the user can edit them after generation
        - `text_margin` is the inner margin of a cell in inches, for packing
          more into a dense table. It defaults to the CELL_INSET_X Slides
          bakes in; a smaller value (0.02 is about as tight as stays legible)
          buys that much width per side back. Falls back to the canvas-wide
          `text_margin` when not given. Horizontal only — Slides gives no
          lever on a cell's top/bottom padding, so tighten rows with `row_h`
          / `header_h` / a smaller `size` instead.

        `row_h` is the **minimum** row height. Rows grow taller on their own
        when text wraps, so the return value is only an estimate. Text that
        doesn't fit in a cell is caught by `audit_text_fit()` before generation.
        """
        ncols = len(headers)
        for i, r in enumerate(rows):
            if len(r) != ncols:
                raise ValueError(t("rows[{i}] has {n} columns but headers has {ncols}",
                                   i=i, n=len(r), ncols=ncols))
        weights = list(col_widths) if col_widths else [1.0] * ncols
        if len(weights) != ncols:
            raise ValueError(t("col_widths length does not match headers"))
        total_w = sum(weights)
        widths = [w * wt / total_w for wt in weights]
        aligns = list(aligns) if aligns else ["START"] + ["CENTER"] * (ncols - 1)
        if len(aligns) != ncols:
            raise ValueError(t("aligns length does not match headers"))
        head_c = header_fill or self.P.primary
        head_fg = readable_on(head_c)
        border_c = border or self.P.border
        h_total = header_h + row_h * len(rows)

        oid = self._oid("t")
        nrows = len(rows) + 1
        reqs = [{"createTable": {
            "objectId": oid, "rows": nrows, "columns": ncols,
            "elementProperties": self._elem_props(x, y, w, h_total)}}]

        # Column widths / row heights (minRowHeight, so rows grow taller with more text)
        for c, cw in enumerate(widths):
            reqs.append({"updateTableColumnProperties": {
                "objectId": oid, "columnIndices": [c],
                "tableColumnProperties": {
                    "columnWidth": {"magnitude": _auth.inches(cw), "unit": "EMU"}},
                "fields": "columnWidth"}})
        reqs.append({"updateTableRowProperties": {
            "objectId": oid, "rowIndices": [0],
            "tableRowProperties": {
                "minRowHeight": {"magnitude": _auth.inches(header_h), "unit": "EMU"}},
            "fields": "minRowHeight"}})
        if rows:
            reqs.append({"updateTableRowProperties": {
                "objectId": oid, "rowIndices": list(range(1, nrows)),
                "tableRowProperties": {
                    "minRowHeight": {"magnitude": _auth.inches(row_h), "unit": "EMU"}},
                "fields": "minRowHeight"}})

        # Keep the borders understated, a single color
        reqs.append({"updateTableBorderProperties": {
            "objectId": oid, "borderPosition": "ALL",
            "tableBorderProperties": {
                "tableBorderFill": {"solidFill": {
                    "color": {"rgbColor": _auth.hex_to_rgb(border_c)}}},
                "weight": {"magnitude": _auth.EMU_PER_PT, "unit": "EMU"},
                "dashStyle": "SOLID"},
            "fields": "tableBorderFill,weight,dashStyle"}})

        def cell_fill(r0, c0, rspan, cspan, color):
            reqs.append({"updateTableCellProperties": {
                "objectId": oid,
                "tableRange": {"location": {"rowIndex": r0, "columnIndex": c0},
                               "rowSpan": rspan, "columnSpan": cspan},
                "tableCellProperties": {
                    "tableCellBackgroundFill": {"solidFill": {
                        "color": {"rgbColor": _auth.hex_to_rgb(color)}}},
                    "contentAlignment": "MIDDLE"},
                "fields": "tableCellBackgroundFill.solidFill,contentAlignment"}})

        # Center all cells vertically (fill color is overridden per row)
        reqs.append({"updateTableCellProperties": {
            "objectId": oid,
            "tableRange": {"location": {"rowIndex": 0, "columnIndex": 0},
                           "rowSpan": nrows, "columnSpan": ncols},
            "tableCellProperties": {"contentAlignment": "MIDDLE"},
            "fields": "contentAlignment"}})
        cell_fill(0, 0, 1, ncols, head_c)
        if zebra:
            for r in range(2, nrows, 2):
                cell_fill(r, 0, 1, ncols, self.P.surfaceAlt)

        cell_margin = (text_margin if text_margin is not None
                       else self.text_margin)
        cell_inset = (self.CELL_INSET_X if cell_margin is None
                      else max(0.0, float(cell_margin)))
        cell_indent = _auth.indent_style(self.CELL_INSET_X - cell_inset)

        def put_text(r, c, text, *, color, bold, fsize, align):
            if text is None or str(text) == "":
                return
            loc = {"rowIndex": r, "columnIndex": c}
            reqs.append({"insertText": {
                "objectId": oid, "cellLocation": loc, "text": str(text)}})
            reqs.append({"updateTextStyle": {
                "objectId": oid, "cellLocation": loc,
                "style": {
                    "fontFamily": self.default_font(),
                    "fontSize": {"magnitude": fsize, "unit": "PT"},
                    "bold": bold,
                    "foregroundColor": {"opaqueColor": {
                        "rgbColor": _auth.hex_to_rgb(color)}}},
                "textRange": {"type": "ALL"},
                "fields": "fontFamily,fontSize,bold,foregroundColor"}})
            pstyle = {"alignment": align, **cell_indent}
            reqs.append({"updateParagraphStyle": {
                "objectId": oid, "cellLocation": loc,
                "style": pstyle, "textRange": {"type": "ALL"},
                "fields": ",".join(pstyle)}})

        hs = header_size or size
        for c, head in enumerate(headers):
            put_text(0, c, head, color=head_fg, bold=True, fsize=hs,
                     align=aligns[c])
        for r, row in enumerate(rows, start=1):
            for c, val in enumerate(row):
                put_text(r, c, val, color=self.P.text, bold=False, fsize=size,
                         align=aligns[c])

        self.deck.requests += reqs
        self._seq += 1
        # What Slides actually draws: a row never gets shorter than its text
        # line plus the cell's fixed top/bottom padding, whatever minRowHeight
        # asks for, and every wrapped line adds a line height on top. Lay out
        # (and audit) with that, or the next element lands on the table.
        def real_h(asked, cells, fsize):
            lines = max([wrapped_lines(str(v), max(cw - 2 * cell_inset, 0.05),
                                       fsize)
                         for v, cw in zip(cells, widths)
                         if v is not None and str(v) != ""] or [1])
            need = (min_table_row_h(fsize)
                    + (lines - 1) * fsize * LINE_EM / 72.0)
            return max(asked, need)
        heights = [real_h(header_h, headers, hs)] + [
            real_h(row_h, row, size) for row in rows]
        h_total = sum(heights)
        self.rects[oid] = (x, y, w, h_total, "TABLE")
        self.elements.append((oid, "TABLE"))
        self.solids.append({"rect": (x, y, w, h_total), "seq": self._seq,
                            "name": t("table {head}", head=str(headers[0])[:12])})
        # Register each cell's text as a target for audit_text_fit / audit_overlaps.
        # A cell's inner padding is CELL_INSET_X left/right (narrower than a
        # shape's TEXT_INSET_X), but it's evaluated conservatively at
        # TEXT_INSET_X. A tightened cell keeps the same slack, so the
        # calibration the auditor was measured against still holds
        audit_inset = cell_inset + (self.TEXT_INSET_X - self.CELL_INSET_X)
        cx0 = x
        for c, cw in enumerate(widths):
            cy0 = y
            for r in range(nrows):
                rh = heights[r]
                text = headers[c] if r == 0 else rows[r - 1][c]
                if text is not None and str(text) != "":
                    self.texts[f"{oid}_r{r}c{c}"] = {
                        "rect": (cx0, cy0, cw, rh), "kind": "TABLE_CELL",
                        "text": str(text), "size": hs if r == 0 else size,
                        "ls": 100, "fill": True, "align": aligns[c],
                        "valign": "MIDDLE", "inset": audit_inset,
                        "seq": self._seq}
                cy0 += rh
            cx0 += cw
        return y + h_total

    # ---- Vertical bar chart ----

    VBAR_VAL_H = 0.24   # height of the value label above the bar
    VBAR_LAB_H = 0.30   # height of the category label below the baseline

    def vbars(self, x, y, w, h, items, *, max_value=None, colors=None, unit="",
              size=10, value_size=10, bar_ratio=0.62) -> float:
        """Vertical bar chart. items are (label, value) or (label, value, display string).

        The baseline is fixed at zero (negative values are not allowed). Bars
        default to a single primary color, and are only color-differentiated
        when a `colors` list is passed (for a deliberate purpose, e.g.
        highlighting a single bar). Values are labeled directly above each
        bar. Only use this for values that have a source. Returns the bottom
        y (= y + h).
        """
        plot_h = h - self.VBAR_VAL_H - self.VBAR_LAB_H
        if plot_h < 0.4:
            raise ValueError(t("h={h} leaves no room for the plot area "
                               "(use at least 0.94in)", h=h))
        vals = [it[1] for it in items]
        if any(v < 0 for v in vals):
            raise ValueError(t("vbars cannot take negative values "
                               "(the baseline is fixed at zero)"))
        mx = max_value or _nice_ceil(max(vals))
        n = len(items)
        cell = w / n
        bw = cell * bar_ratio
        base_y = y + self.VBAR_VAL_H + plot_h

        self.line(x, base_y, x + w, base_y, color=self.P.border, weight=1.0,
                  free=True)
        for i, item in enumerate(items):
            name, value = item[0], item[1]
            caption = item[2] if len(item) > 2 else _fmt(value) + unit
            c = (colors[i] if isinstance(colors, (list, tuple))
                 else colors) or self.P.primary
            bx = x + i * cell + (cell - bw) / 2
            bh = plot_h * value / mx
            if bh > 0.005:
                self.shape(bx, base_y - bh, bw, bh, kind="RECTANGLE",
                           fill=c, stroke=None)
            self.label(bx - 0.25, base_y - bh - self.VBAR_VAL_H, bw + 0.5,
                       self.VBAR_VAL_H - 0.02, caption, size=value_size,
                       bold=True, align="CENTER", valign="BOTTOM",
                       color=self.P.text)
            self.label(x + i * cell, base_y + 0.04, cell, self.VBAR_LAB_H - 0.04,
                       name, size=size, align="CENTER", valign="TOP",
                       color=self.P.text)
        return y + h

    def vbars_grouped(self, x, y, w, h, categories, series, *, max_value=None,
                      colors=None, unit="", size=10, value_size=8.5,
                      legend=True, values=True) -> float:
        """Grouped vertical bars. categories is the x-axis, series is [(series name, [values, ...]), ...].

        Series colors follow the fixed order of `Palette.series()`. The
        legend is a single row on top. Returns the bottom y (= y + h).
        """
        pairs = _series_pairs(series)
        ns, ncat = len(pairs), len(categories)
        for name, vs in pairs:
            if len(vs) != ncat:
                raise ValueError(t("series \"{name}\" has {n} values but categories "
                                   "has {ncat}", name=name, n=len(vs), ncat=ncat))
            if any(v < 0 for v in vs):
                raise ValueError(t("vbars_grouped cannot take negative values "
                                   "(the baseline is fixed at zero)"))
        cols = list(colors) if colors else self.P.series(ns)
        leg_h = 0.28 if (legend and ns >= 2) else 0.0
        if leg_h:
            self._legend_row(x, y, w, [(name, cols[i])
                                       for i, (name, _) in enumerate(pairs)],
                             size=size)
        plot_top = y + leg_h + self.VBAR_VAL_H
        plot_h = h - leg_h - self.VBAR_VAL_H - self.VBAR_LAB_H
        if plot_h < 0.4:
            raise ValueError(t("h={h} leaves no room for the plot area", h=h))
        mx = max_value or _nice_ceil(max(v for _, vs in pairs for v in vs))
        base_y = plot_top + plot_h
        cell = w / ncat
        group_w = cell * 0.72
        gap = 0.03
        bw = (group_w - gap * (ns - 1)) / ns

        self.line(x, base_y, x + w, base_y, color=self.P.border, weight=1.0,
                  free=True)
        for ci, cat in enumerate(categories):
            gx = x + ci * cell + (cell - group_w) / 2
            for si, (_, vs) in enumerate(pairs):
                v = vs[ci]
                bx = gx + si * (bw + gap)
                bh = plot_h * v / mx
                if bh > 0.005:
                    self.shape(bx, base_y - bh, bw, bh, kind="RECTANGLE",
                               fill=cols[si], stroke=None)
                if values:
                    self.label(bx - 0.18, base_y - bh - 0.20, bw + 0.36, 0.18,
                               _fmt(v) + unit, size=value_size, align="CENTER",
                               valign="BOTTOM", color=self.P.text)
            self.label(x + ci * cell, base_y + 0.04, cell, self.VBAR_LAB_H - 0.04,
                       cat, size=size, align="CENTER", valign="TOP",
                       color=self.P.text)
        return y + h

    def vbars_stacked(self, x, y, w, h, categories, series, *, max_value=None,
                      colors=None, unit="", size=10, value_size=8.5,
                      legend=True, values=False, totals=True,
                      bar_ratio=0.55) -> float:
        """Stacked vertical bars. Compares how the breakdown (composition) changes across categories.

        categories is the x-axis, series is [(series name, [values, ...]), ...].
        The first series is stacked from the bottom. Series colors follow the
        fixed order of `Palette.series()`. Totals are labeled directly above
        each bar, and in-segment values are drawn only when `values=True`,
        **and only for segments tall enough to hold the label** (no labels
        outside the stack, since those invite misreading). Returns the
        bottom y (= y + h).

        With more than 4 series, the breakdown becomes unreadable. Fold the
        tail into "other" before passing it in.
        """
        pairs = _series_pairs(series)
        ns, ncat = len(pairs), len(categories)
        for name, vs in pairs:
            if len(vs) != ncat:
                raise ValueError(t("series \"{name}\" has {n} values but categories "
                                   "has {ncat}", name=name, n=len(vs), ncat=ncat))
            if any(v < 0 for v in vs):
                raise ValueError(t("vbars_stacked cannot take negative values "
                                   "(the baseline is fixed at zero)"))
        cols = list(colors) if colors else self.P.series(ns)
        leg_h = 0.28 if (legend and ns >= 2) else 0.0
        if leg_h:
            self._legend_row(x, y, w, [(name, cols[i])
                                       for i, (name, _) in enumerate(pairs)],
                             size=size)
        val_h = self.VBAR_VAL_H if totals else 0.06
        plot_top = y + leg_h + val_h
        plot_h = h - leg_h - val_h - self.VBAR_LAB_H
        if plot_h < 0.4:
            raise ValueError(t("h={h} leaves no room for the plot area", h=h))
        sums = [sum(vs[ci] for _, vs in pairs) for ci in range(ncat)]
        # No axis ticks are drawn, so a "nice" upper bound isn't needed.
        # With _nice_ceil, a rounding like 260 → 500 would leave the top
        # half of the plot empty
        mx = max_value or max(sums) * 1.05
        base_y = plot_top + plot_h
        cell = w / ncat
        bw = cell * bar_ratio

        self.line(x, base_y, x + w, base_y, color=self.P.border, weight=1.0,
                  free=True)
        for ci, cat in enumerate(categories):
            bx = x + ci * cell + (cell - bw) / 2
            top = base_y
            for si, (_, vs) in enumerate(pairs):
                sh = plot_h * vs[ci] / mx
                if sh > 0.005:
                    self.shape(bx, top - sh, bw, sh, kind="RECTANGLE",
                               fill=cols[si], stroke=None)
                    # The value at the segment's center. Not drawn on a segment shorter than the text's line height
                    if values and sh >= value_size * 1.6 / 72.0:
                        self.label(bx, top - sh / 2 - 0.09, bw, 0.18,
                                   _fmt(vs[ci]), size=value_size, align="CENTER",
                                   valign="MIDDLE", color=readable_on(cols[si]))
                top -= sh
            if totals:
                self.label(bx - 0.25, top - self.VBAR_VAL_H, bw + 0.5,
                           self.VBAR_VAL_H - 0.02, _fmt(sums[ci]) + unit,
                           size=value_size + 1, bold=True, align="CENTER",
                           valign="BOTTOM", color=self.P.text)
            self.label(x + ci * cell, base_y + 0.04, cell, self.VBAR_LAB_H - 0.04,
                       cat, size=size, align="CENTER", valign="TOP",
                       color=self.P.text)
        return y + h

    def _legend_row(self, x, y, w, entries, *, size=10) -> float:
        """Legend that lays out a color swatch + name in a left-aligned row. entries is [(name, color), ...]."""
        ex = x
        for name, c in entries:
            # The label box is text width + text inset (0.1in left/right) +
            # margin. Cutting it exact causes wrapping in Slides' actual rendering
            tw = self._em(str(name)) * size / 72.0 * 1.1 + 0.30
            self.shape(ex, y + 0.075, 0.16, 0.11, kind="RECTANGLE",
                       fill=c, stroke=None)
            self.label(ex + 0.20, y, tw, 0.26, str(name), size=size,
                       align="START", valign="MIDDLE", color=self.P.text)
            ex += 0.20 + tw + 0.18
        if ex - 0.30 > x + w:
            print(t("  warn: the legend does not fit in {w:.1f}in "
                    "(needs {need:.1f}in). Shorten the series names",
                    w=w, need=ex - 0.30 - x), file=sys.stderr)
        return y + 0.26

    # ---- Line chart ----

    def linechart(self, x, y, w, h, labels, series, *, y_min=0, y_max=None,
                  grid=4, unit="", markers=True, size=9.5, legend=True,
                  axis_w=0.6, end_values=False, forecast_from=None,
                  divider_labels=None, ref_lines=None,
                  label_every=None) -> float:
        """Line chart. labels are the x-axis ticks, series is [(series name, [values, ...]), ...].

        There is only one axis. Two series with different scales should be
        split into separate charts, or drawn with `combochart` when they are
        related quantities over the same periods.
        `grid` is the number of horizontal grid divisions; tick values are
        shown in the `axis_w`-wide area on the left (the unit is only
        attached to the topmost tick). If `y_max` is omitted, an upper bound
        is chosen so the ticks land on round numbers.

        - A value may be `None`: the line breaks there (a series that
          starts later, a year with no data). No point is invented.
        - `end_values` labels the last point of each series, set to the
          right of the plot so the label never sits on the line: True is
          the value, "name" the series name (in place of a legend), "both"
          name and value. Labels of neighbouring series are pushed apart.
        - `forecast_from` is the index of the first forecast point:
          segments from there on are dashed, and a vertical divider sits
          between the last actual and the first forecast, headed by
          `divider_labels` (default ["Actual", "Forecast"] in the label
          language).
        - `ref_lines` is `[{"value": v, "label": "..."}]`: dashed horizontal
          lines (a target, a 2010 level) labelled at the right end.
        - `label_every` shows every n-th x label. Unset, it is chosen so no
          label wraps ("2010" never breaks into "201 / 0").

        Returns the bottom y (= y + h).
        """
        pairs = _series_pairs(series)
        ns, npt = len(pairs), len(labels)
        for name, vs in pairs:
            if len(vs) != npt:
                raise ValueError(t("series \"{name}\" has {n} values but labels "
                                   "has {npt}", name=name, n=len(vs), npt=npt))
        cols = self.P.series(ns)
        show_names = end_values in ("name", "both")
        leg_h = 0.28 if (legend and ns >= 2 and not show_names) else 0.0
        lab_h = 0.28
        allv = [v for _, vs in pairs for v in vs if v is not None]
        allv += [float(r["value"]) for r in (ref_lines or [])]
        if not allv:
            raise ValueError(t("linechart: every value is empty"))
        mn = y_min
        if y_max is not None:
            mx = y_max
        else:
            # Use "a nice step × the number of divisions" as the upper bound,
            # so the ticks land on round numbers like 100 / 200 / ...
            raw = max(allv)
            step = _nice_ceil((raw - mn) / grid) if raw > mn else 1.0
            mx = mn + step * grid
        if mx <= mn:
            raise ValueError(t("y_max ({mx}) must be greater than y_min ({mn})",
                               mx=mx, mn=mn))

        # Decide the tick label strings first, and reserve an axis width wide
        # enough that the longest one doesn't wrap (Slides' actual rendering
        # takes up more space than the estimate, so the factor is kept generous)
        ticks = [_fmt(mn + g / grid * (mx - mn)) + (unit if g == grid else "")
                 for g in range(grid + 1)]
        need_w = max(self._em(t) for t in ticks) * 8.5 / 72.0 * 1.2 + 0.34
        axis_w = max(axis_w, need_w)

        # End labels and reference labels sit right of the plot
        def last_point(vs):
            for i in range(len(vs) - 1, -1, -1):
                if vs[i] is not None:
                    return i, vs[i]
            return None, None

        def end_text(name, v):
            if end_values == "name":
                return str(name)
            if end_values == "both":
                return f"{name} {_fmt(v)}{unit}"
            return _fmt(v) + unit

        right_txt = []
        if end_values:
            for name, vs in pairs:
                _, v = last_point(vs)
                if v is not None:
                    right_txt.append(end_text(name, v))
        right_txt += [str(r.get("label", "")) for r in (ref_lines or [])]
        # The label box keeps a 0.1in inset each side, and bold digits run
        # wider than the em estimate: without the margin "80ms" wrapped
        right_w = (max(self._em(s_) for s_ in right_txt) * 8.5 / 72.0 * 1.15 + 0.4
                   if right_txt else 0.0)
        right_w = min(right_w, w * 0.3)

        if leg_h:
            self._legend_row(x + axis_w, y,  w - axis_w,
                             [(name, cols[i]) for i, (name, _) in enumerate(pairs)],
                             size=size)
        div_h = 0.22 if forecast_from is not None else 0.0
        px0, pw = x + axis_w, w - axis_w - right_w
        py0 = y + leg_h + div_h + 0.08
        ph = h - leg_h - div_h - lab_h - 0.08
        if ph < 0.6 or pw < 1.0:
            raise ValueError(t("w={w} h={h} leaves no room for the plot area",
                               w=w, h=h))

        def ypos(v):
            return py0 + ph - (v - mn) / (mx - mn) * ph

        # Grid and ticks. Only the baseline is a solid line; the rest are understated dashed lines
        for g in range(grid + 1):
            frac = g / grid
            gy = py0 + ph - frac * ph
            self.line(px0, gy, px0 + pw, gy,
                      color=self.P.border if g == 0 else lighten(self.P.border, 0.5),
                      weight=1.0 if g == 0 else 0.75, dashed=g > 0, free=True)
            self.label(x, gy - 0.10, axis_w - 0.08, 0.2, ticks[g], size=8.5,
                       align="END", valign="MIDDLE", color=self.P.muted)

        step = pw / npt
        xs = [px0 + (i + 0.5) * step for i in range(npt)]
        # Thin the x labels until the widest fits its slot on one line
        widest = max((self._em(str(lab)) for lab in labels), default=0)
        need = widest * size / 72.0 + 2 * self.TEXT_INSET_X + 0.04
        every = label_every or max(1, math.ceil(need / step))
        slot = step * every
        for i, lab in enumerate(labels):
            if (npt - 1 - i) % every:
                continue    # count back from the last label, which always shows
            self.label(xs[i] - slot / 2, py0 + ph + 0.05, slot, lab_h - 0.05,
                       str(lab), size=size, align="CENTER", valign="TOP",
                       color=self.P.text)

        if forecast_from is not None and 0 < forecast_from < npt:
            dx = (xs[forecast_from - 1] + xs[forecast_from]) / 2
            self.line(dx, py0 - div_h + 0.02, dx, py0 + ph, color=self.P.muted,
                      weight=0.75, dashed=True, free=True)
            names = divider_labels or [self._label("charts.actual"),
                                       self._label("charts.forecast")]
            self.label(dx - 1.2, py0 - div_h, 1.15, div_h, names[0], size=8,
                       align="END", valign="MIDDLE", color=self.P.muted)
            self.label(dx + 0.05, py0 - div_h, 1.15, div_h, names[1], size=8,
                       align="START", valign="MIDDLE", color=self.P.muted)

        # Labels right of the plot: series ends and reference lines, which
        # are pushed apart together below
        ends = []
        for r in ref_lines or []:
            ry = ypos(float(r["value"]))
            self.line(px0, ry, px0 + pw, ry, color=self.P.muted, weight=1.0,
                      dashed=True, free=True)
            if r.get("label"):
                ends.append([ry, str(r["label"]), self.P.muted, False])

        for si, (name, vs) in enumerate(pairs):
            c = cols[si]
            for i in range(npt - 1):
                if vs[i] is None or vs[i + 1] is None:
                    continue
                dashed = forecast_from is not None and i + 1 >= forecast_from
                self.line(xs[i], ypos(vs[i]), xs[i + 1], ypos(vs[i + 1]),
                          color=c, weight=2.0, dashed=dashed, free=True)
            if markers:
                mr = 0.05
                for i in range(npt):
                    if vs[i] is None:
                        continue
                    self.shape(xs[i] - mr, ypos(vs[i]) - mr, mr * 2, mr * 2,
                               kind="ELLIPSE", fill=c, stroke=self.P.white,
                               stroke_weight=1.0)
            if end_values:
                li, v = last_point(vs)
                if li is not None:
                    ends.append([ypos(v), end_text(name, v), c, True])
        # Set the end labels right of the plot, pushed apart to 0.2in
        ends.sort(key=lambda e: e[0])
        for k in range(1, len(ends)):
            if ends[k][0] - ends[k - 1][0] < 0.2:
                ends[k][0] = ends[k - 1][0] + 0.2
        for ey, txt, c, bold in ends:
            if contrast_ratio(c, self.P.page) < 3.0:
                c = self.P.text     # a pale series still gets a legible label
            self.label(px0 + pw + 0.06, ey - 0.1, right_w - 0.06, 0.2, txt,
                       size=8.5 if bold else 8, bold=bold, color=c,
                       valign="MIDDLE")
        return y + h

    # ---- Bars + line on two axes ----

    def combochart(self, x, y, w, h, labels, bars, line, *, bar_unit="",
                   line_unit="", grid=4, size=9.5, axis_w=0.6) -> float:
        """Bars on the left axis and a line on the right. Returns the bottom y.

        For two related quantities with different units over the same periods
        (orders and response time). `bars` and `line` are (name, values).
        Both axes start at 0 and cannot be truncated or given a chosen top,
        because rescaling one axis is how a dual-axis chart invents a crossing
        or a correlation. Each axis is colored like its series and the legend
        names its side. A source is required on the page, as for any chart.
        """
        npt = len(labels)
        named = [(str(bars[0]), list(bars[1])), (str(line[0]), list(line[1]))]
        for name, vs in named:
            if len(vs) != npt:
                raise ValueError(t("series \"{name}\" has {n} values but labels "
                                   "has {npt}", name=name, n=len(vs), npt=npt))
            if not vs or min(vs) < 0 or max(vs) <= 0:
                raise ValueError(t("combochart needs non-negative values with "
                                   "a positive maximum (series \"{name}\")",
                                   name=name))
        bar_c, line_c = self.P.primary, self.P.info
        bar_fill = lighten(bar_c, 0.6)
        tops = [_nice_ceil(max(vs) / grid) * grid for _, vs in named]
        left = [_fmt(g / grid * tops[0]) + (bar_unit if g == grid else "")
                for g in range(grid + 1)]
        right = [_fmt(g / grid * tops[1]) + (line_unit if g == grid else "")
                 for g in range(grid + 1)]
        lw = max(axis_w, max(self._em(s) for s in left) * 8.5 / 72.0 * 1.2 + 0.34)
        rw = max(axis_w, max(self._em(s) for s in right) * 8.5 / 72.0 * 1.2 + 0.34)
        leg_h, lab_h = 0.28, 0.28
        px0, pw = x + lw, w - lw - rw
        py0 = y + leg_h + 0.08
        ph = h - leg_h - lab_h - 0.08
        if ph < 0.6 or pw < 1.0:
            raise ValueError(t("w={w} h={h} leaves no room for the plot area",
                               w=w, h=h))
        # Slide text follows the deck's language, not the CLI's (GSLIDES_LANG)
        def side(name, ja, en):
            wide = self._em(name) != len(name) * 0.5
            return f"{name}（{ja}）" if wide else f"{name} ({en})"

        self._legend_row(px0, y, pw,
                         [(side(named[0][0], "左軸", "left axis"), bar_fill),
                          (side(named[1][0], "右軸", "right axis"), line_c)],
                         size=size)

        def ypos(v, top):
            return py0 + ph - v / top * ph

        for g in range(grid + 1):
            gy = py0 + ph - g / grid * ph
            self.line(px0, gy, px0 + pw, gy,
                      color=self.P.border if g == 0 else lighten(self.P.border, 0.5),
                      weight=1.0 if g == 0 else 0.75, dashed=g > 0, free=True)
            self.label(x, gy - 0.10, lw - 0.08, 0.2, left[g], size=8.5,
                       align="END", valign="MIDDLE", color=bar_c)
            self.label(px0 + pw + 0.08, gy - 0.10, rw - 0.08, 0.2, right[g],
                       size=8.5, align="START", valign="MIDDLE", color=line_c)

        cell = pw / npt
        bw = cell * 0.62
        xs = [px0 + (i + 0.5) * cell for i in range(npt)]
        for i, lab in enumerate(labels):
            bh = named[0][1][i] / tops[0] * ph
            if bh > 0.005:
                self.shape(xs[i] - bw / 2, py0 + ph - bh, bw, bh,
                           kind="RECTANGLE", fill=bar_fill, stroke=None)
            self.label(xs[i] - cell / 2, py0 + ph + 0.05, cell, lab_h - 0.05,
                       str(lab), size=size, align="CENTER", valign="TOP",
                       color=self.P.text)
        vs = named[1][1]
        for i in range(npt - 1):
            self.line(xs[i], ypos(vs[i], tops[1]), xs[i + 1], ypos(vs[i + 1], tops[1]),
                      color=line_c, weight=2.0, free=True)
        mr = 0.05
        for i in range(npt):
            self.shape(xs[i] - mr, ypos(vs[i], tops[1]) - mr, mr * 2, mr * 2,
                       kind="ELLIPSE", fill=line_c, stroke=self.P.white,
                       stroke_weight=1.0)
        return y + h

    # ---- Pie / donut chart ----

    def pie(self, x, y, size, items, *, donut=True, colors=None,
            legend_w=None, label_size=10, unit="", bg="#FFFFFF") -> float:
        """Pie chart (donut by default). items is [(label, value), ...].

        Since the Slides API has no primitive for an angle-specified pie
        slice, only the circle itself is rasterized from SVG to PNG and
        pasted as an image (needs cairosvg or rsvg-convert). The legend is
        drawn as shapes on the right, so text auditing works on it as
        usual. In `--dry-run`, a circular placeholder of the same size is
        placed instead of the circle, so only coordinates are checked.

        - Only use this to show composition ratios. With 7 or more series,
          fold them into "other" or switch to a bar chart (vbars / hbars)
        - Drawn clockwise from 12 o'clock, in the order passed (never
          reordered)
        - The donut's hole and the slice separators are filled with the
          `bg` color (white by default). On a slide with a non-white
          background, set `bg` to match the background color

        Returns the bottom y (= y + size).
        """
        vals = [float(v) for _, v in items]
        if any(v < 0 for v in vals) or sum(vals) <= 0:
            raise ValueError(t("pie needs positive values with a positive sum"))
        if len(items) > 6:
            print(t("  warn: {n} slices is too many for a pie chart. "
                    "Fold them into \"other\" or consider a bar chart",
                    n=len(items)), file=sys.stderr)
        cols = list(colors) if colors else self.P.series(len(items))
        total = sum(vals)

        if getattr(self.deck, "dry", False):
            self.shape(x, y, size, size, kind="ELLIPSE",
                       fill=self.P.surface, stroke=self.P.border)
        else:
            png = self._pie_png(vals, cols, donut, bg)
            self.image(x, y, size, size, png, fit="contain",
                       alt=self._label("charts.pie_alt")
                       + ", ".join(str(n) for n, _ in items))

        lx = x + size + 0.25
        lw = legend_w or 2.4
        row_h = 0.30
        ly = y + max(0.0, (size - row_h * len(items)) / 2)
        for i, (name, v) in enumerate(items):
            ry = ly + i * row_h
            self.shape(lx, ry + 0.085, 0.16, 0.13, kind="RECTANGLE",
                       fill=cols[i], stroke=None)
            pct = v / total * 100
            cap = (f"{name}  {_fmt(v)}{unit}"
                   + self._label("charts.pie_pct").format(pct=f"{pct:.0f}") if unit
                   else f"{name}  {pct:.0f}%")
            self.label(lx + 0.26, ry, lw - 0.26, row_h, cap, size=label_size,
                       align="START", valign="MIDDLE", color=self.P.text)
        return y + size

    def _pie_png(self, vals, cols, donut, bg) -> str:
        """Assemble the pie-chart SVG, rasterize it to PNG, and return the path."""
        px = 1024
        cx = cy = px / 2
        r = px / 2 - 8
        key = hashlib.sha256(
            f"{vals}|{cols}|{donut}|{bg}".encode()).hexdigest()[:16]
        os.makedirs(CACHE_DIR, exist_ok=True)
        path = os.path.join(CACHE_DIR, f"pie-{key}.png")
        if os.path.exists(path):
            return path

        total = sum(vals)
        parts = []
        a0 = -90.0
        for v, c in zip(vals, cols):
            if v <= 0:
                continue
            sweep = v / total * 360.0
            if sweep >= 360.0 - 1e-6:
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>')
            else:
                a1 = a0 + sweep
                x1 = cx + r * math.cos(math.radians(a0))
                y1 = cy + r * math.sin(math.radians(a0))
                x2 = cx + r * math.cos(math.radians(a1))
                y2 = cy + r * math.sin(math.radians(a1))
                large = 1 if sweep > 180 else 0
                # The separator is made with a ~2px-equivalent outline (a visual separation, not a gap in the data)
                parts.append(
                    f'<path d="M{cx:.2f},{cy:.2f} L{x1:.2f},{y1:.2f} '
                    f'A{r:.2f},{r:.2f} 0 {large} 1 {x2:.2f},{y2:.2f} Z" '
                    f'fill="{c}" stroke="{bg}" stroke-width="5"/>')
            a0 += sweep
        if donut:
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r * 0.56:.2f}" '
                         f'fill="{bg}"/>')
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
               f'viewBox="0 0 {px} {px}">' + "".join(parts) + "</svg>")

        tmp = path + f".{os.getpid()}.part"
        try:
            if not (_try_cairosvg(svg, tmp, px) or _try_cli(svg, tmp, px)):
                raise RuntimeError(
                    t("Failed to rasterize the pie chart. "
                      "Run pip install cairosvg (or brew install librsvg)"))
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return path

    # ---- Pareto chart ----

    # "Other" is not a single factor, so it's placed last regardless of its size
    PARETO_OTHER = {"その他", "other"}

    def pareto(self, x, y, w, h, items, *, unit="", size=9.5, threshold=80,
               axis_w=0.6) -> float:
        """Pareto chart (composition-ratio bars + cumulative-ratio line). Returns the bottom y.

        items is (label, value). Automatically sorted in descending order of
        value ("other" is always placed last regardless of size). Following
        the no-dual-axes convention (see linechart), both the bars and the
        line are plotted on a single **composition ratio (%)** axis. Bars
        are labeled with the raw value, and line points with the cumulative
        %. A dashed line is drawn at the threshold height (default 80; 0
        hides it), showing whether a small number of top factors can
        account for most of the total. Only use this for quantities where a
        total is meaningful, such as counts or amounts. A source is required.
        """
        norm = []
        for it in items:
            name, v = it[0], it[1]
            if not isinstance(v, (int, float)) or v <= 0:
                raise ValueError(t("pareto needs positive values "
                                   "(item '{name}' is {v})", name=name, v=v))
            norm.append((str(name), float(v)))
        n = len(norm)
        if not 3 <= n <= 10:
            raise ValueError(t("pareto takes 3 to 10 items, got {n}. "
                               "Fold the tail into \"other\"", n=n))
        head = [p for p in norm if p[0].lower() not in self.PARETO_OTHER]
        tail = [p for p in norm if p[0].lower() in self.PARETO_OTHER]
        head.sort(key=lambda p: -p[1])
        norm = head + tail
        total = sum(v for _, v in norm)
        shares = [v / total * 100 for _, v in norm]
        cums, acc = [], 0.0
        for s in shares:
            acc += s
            cums.append(acc)

        lab_h = 0.30
        val_h = 0.30          # height that keeps the cumulative label at the 100% point from overflowing the area
        ticks = [f"{p}%" for p in (0, 25, 50, 75, 100)]
        need_w = max(self._em(s) for s in ticks) * 8.5 / 72.0 * 1.2 + 0.30
        axis_w = max(axis_w, need_w)
        px0, pw = x + axis_w, w - axis_w
        py0 = y + val_h
        ph = h - val_h - lab_h
        if ph < 0.8 or pw < 1.5:
            raise ValueError(t("w={w} h={h} leaves no room for the plot area",
                               w=w, h=h))

        def ypos(pct):
            return py0 + ph - pct / 100.0 * ph

        for g, tick in enumerate(ticks):
            gy = ypos(g * 25)
            self.line(px0, gy, px0 + pw, gy,
                      color=self.P.border if g == 0 else lighten(self.P.border, 0.5),
                      weight=1.0 if g == 0 else 0.75, dashed=g > 0, free=True)
            self.label(x, gy - 0.10, axis_w - 0.08, 0.2, tick, size=8.5,
                       align="END", valign="MIDDLE", color=self.P.muted)
        if threshold:
            ty = ypos(threshold)
            self.line(px0, ty, px0 + pw, ty, color=self.P.danger,
                      weight=1.2, dashed=True, free=True)
            self.label(px0 + pw - 0.72, ty - 0.22, 0.72, 0.18,
                       f"{_fmt(threshold)}%", size=8, bold=True,
                       align="END", valign="BOTTOM", color=self.P.danger)

        cell = pw / n
        bw = cell * 0.62
        base_y = py0 + ph
        line_c = self.P.info
        xs = [px0 + (i + 0.5) * cell for i in range(n)]
        for i, (name, v) in enumerate(norm):
            bx = px0 + i * cell + (cell - bw) / 2
            bh = ph * shares[i] / 100.0
            if bh > 0.005:
                self.shape(bx, base_y - bh, bw, bh, kind="RECTANGLE",
                           fill=self.P.primary, stroke=None)
            # The raw value goes near the top inside the bar. Placing it outside the bar would collide with the cumulative line/%
            if bh >= 0.26:
                self.label(bx, base_y - bh + 0.02, bw, 0.2, _fmt(v) + unit,
                           size=8.5, bold=True, align="CENTER", valign="TOP",
                           color=readable_on(self.P.primary))
            self.label(px0 + i * cell, base_y + 0.04, cell, lab_h - 0.04,
                       name, size=size, align="CENTER", valign="TOP",
                       color=self.P.text)
        for i in range(n - 1):
            self.line(xs[i], ypos(cums[i]), xs[i + 1], ypos(cums[i + 1]),
                      color=line_c, weight=2.0, free=True)
        mr = 0.05
        for i in range(n):
            self.shape(xs[i] - mr, ypos(cums[i]) - mr, mr * 2, mr * 2,
                       kind="ELLIPSE", fill=line_c, stroke=self.P.white,
                       stroke_weight=1.0)
            # The cumulative % goes above the point. It would become
            # unreadable if it overlapped the grid or the line, so a backing
            # shape is drawn (the same treatment as linechart's end_values)
            txt = f"{cums[i]:.0f}%"
            tw = self._em(txt) * 8.5 / 72.0 + 0.10
            ly = ypos(cums[i]) - 0.26
            self.shape(xs[i] - tw / 2, ly, tw, 0.18, kind="RECTANGLE",
                       fill=self.P.page, stroke=None)
            self.label(xs[i] - 0.4, ly, 0.8, 0.18, txt, size=8.5, bold=True,
                       align="CENTER", valign="MIDDLE", color=line_c)
        return y + h
