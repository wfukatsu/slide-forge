#!/usr/bin/env python3
"""Color utilities.

Shared by all five of `diagrams` / `charts` / `illustrations` / `patterns` /
`images`. Since those modules import each other, the common color math lives
here to avoid circular imports.

For backward compatibility, the same names are also re-exported from
`diagrams` (`from diagrams import lighten` continues to work as before).
"""
from __future__ import annotations


def _clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))


def mix(hex_a: str, hex_b: str, t: float) -> str:
    """Mix hex_a and hex_b by t (0→a, 1→b)."""
    a = [int(hex_a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex_b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(_clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lighten(hex_color: str, t: float) -> str:
    """Blend toward white. t=0 gives the original color, t=1 gives white."""
    return mix(hex_color, "#FFFFFF", t)


def darken(hex_color: str, t: float) -> str:
    return mix(hex_color, "#000000", t)


def relative_luminance(hex_color: str) -> float:
    ch = []
    for i in (0, 2, 4):
        c = int(hex_color.lstrip("#")[i:i + 2], 16) / 255
        ch.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def contrast_ratio(a: str, b: str) -> float:
    l1, l2 = relative_luminance(a), relative_luminance(b)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def readable_on(bg: str, dark: str = "#0F172A", light: str = "#FFFFFF") -> str:
    """Return whichever text color has higher contrast against the background."""
    return dark if contrast_ratio(bg, dark) >= contrast_ratio(bg, light) else light


# design-system role -> Palette attribute (positive/negative keep the old names)
_ROLE_ATTR = {
    "primary": "primary", "primaryDark": "primaryDark", "title": "title",
    "text": "text", "muted": "muted", "page": "page", "surface": "surface",
    "surfaceAlt": "surfaceAlt", "border": "border", "highlight": "highlight",
    "label": "label", "positive": "success", "negative": "danger",
    "info": "info", "warning": "warning", "onDark": "onDark",
    "onDarkMuted": "onDarkMuted", "panel": "panel", "rowAlt": "rowAlt",
    "mutedFill": "mutedFill",
}


class Palette:
    """Build the diagram color set from the template's colorScheme.

    `style` is the template's optional "style" block. Only its "palette" key
    is read here: "sequential" paints chart series as one hue from dark to
    light (the consulting format, references/consulting-format.md) instead
    of the categorical order below. A template without the key keeps the
    categorical order, so existing decks render exactly as before.
    """

    def __init__(self, colors: dict, style: dict | None = None):
        c = colors
        self.style = dict(style or {})
        self.primary = c.get("accent5", "#2673BB")
        self.primaryDark = darken(self.primary, 0.35)
        self.success = c.get("accent1", "#63C045")
        self.danger = c.get("accent2", "#EE2155")
        self.info = c.get("accent3", "#0985FD")
        self.warning = c.get("accent4", "#FFEF24")
        self.text = c.get("dark1", "#0F172A")
        self.muted = c.get("dark2", "#6B7280")
        self.surface = lighten(self.primary, 0.92)
        self.surfaceAlt = c.get("light2", "#F9FAFB")
        self.border = lighten(self.primary, 0.65)
        self.white = "#FFFFFF"
        # Slide background color. Using this color for panels placed behind text
        # blends naturally with both light and dark templates
        self.page = c.get("light1", "#FFFFFF")
        # The one colour that marks the focal item (a bar, a column, a
        # bubble). The consulting format uses a single accent against a
        # monochrome chart; other templates fall back to the warning hue.
        self.highlight = self.style.get("highlight") or c.get("accent4", "#D97706")
        # The tracker (chapter label over a title). Teal in the consulting
        # look; a template without a design system keeps the success slot,
        # which is what drew it before roles existed.
        self.label = self.success
        self.title = self.text
        # Text on a filled band, and the paler line under it
        self.onDark = "#FFFFFF"
        self.onDarkMuted = "#E8F1FA"
        # Near-white fills: a panel behind a diagram, the alternate table row,
        # a muted chip. Kept at their long-standing values unless a design
        # system names them.
        self.panel = "#FBFCFE"
        self.rowAlt = "#F7F9FC"
        self.mutedFill = "#F4F6F9"
        # A design system names its colours by role (scripts/design_system.py).
        # Each named role replaces the value guessed from the theme slots
        # above; roles it leaves out keep that guess.
        roles = self.style.get("roles") or {}
        for role, attr in _ROLE_ATTR.items():
            if roles.get(role):
                setattr(self, attr, roles[role])
        if roles.get("primary") and not roles.get("primaryDark"):
            self.primaryDark = darken(self.primary, 0.35)
        if roles.get("primary") and not roles.get("surface"):
            self.surface = lighten(self.primary, 0.92)
        if roles.get("primary") and not roles.get("border"):
            self.border = lighten(self.primary, 0.65)
        self._categorical = list(self.style.get("categorical") or [])

    def series(self, n: int) -> list[str]:
        """Return n series colors. Cycles through theme-derived colors in order,
        extending with lightness variants once they run out.

        The order is **fixed** (chart series are always painted in this order;
        never cycled or reordered). This order passed color-vision-deficiency
        validation: a back-to-back primary → info blue pair is indistinguishable
        (ΔE 10.5 < 15), and warning's yellow nearly disappears against white, so
        the sequence is blue → green → cyan → red → dark yellow, with yellow
        darkened specifically for charts (every adjacent pair reaches CVD
        ΔE ≥ 9.2 / normal vision ΔE ≥ 27). Green and dark yellow fall below a
        3:1 contrast ratio against a white background, so charts using them
        must always add a legend and direct labels.
        """
        if self.style.get("palette") == "sequential":
            return self.sequential(n)
        chart_yellow = "#C7A500"
        base = self._categorical or \
            [self.primary, self.success, self.info, self.danger, chart_yellow]
        out = []
        for i in range(n):
            c = base[i % len(base)]
            round_ = i // len(base)
            out.append(c if round_ == 0 else lighten(c, min(0.55, 0.22 * round_)))
        return out

    def shade(self, t: float) -> str:
        """A point on the single-hue scale: 0 is the darkest, 1 the palest.

        The scale is the template's "style.scale" (two or more stops, dark
        to pale), else the primary blended toward white. Stops let a template
        keep its blues blue: lightening a dark navy toward white alone turns
        it grey.
        """
        t = max(0.0, min(1.0, float(t)))
        stops = [c for c in (self.style.get("scale") or []) if isinstance(c, str)]
        if len(stops) < 2:
            return lighten(self.primary, 0.85 * t)
        pos = t * (len(stops) - 1)
        i = min(int(pos), len(stops) - 2)
        return mix(stops[i], stops[i + 1], pos - i)

    def sequential(self, n: int) -> list[str]:
        """n shades of the single-hue scale, darkest first: an ordered scale.

        For segments that have an order (size bands, stages, priority), or
        for any series in the consulting format, where colour carries no
        meaning of its own and one accent marks the focus. Few series stay
        in the dark half of the scale, so a two-line chart is not one dark
        line and one barely visible; pair it with a legend and direct
        labels, as for any multi-series chart.
        """
        if n <= 0:
            return []
        if n == 1:
            return [self.shade(0.0)]
        end = min(1.0, 0.36 * (n - 1))
        return [self.shade(end * i / (n - 1)) for i in range(n)]
