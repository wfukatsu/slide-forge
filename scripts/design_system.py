#!/usr/bin/env python3
"""Design systems: a brand's colours and type, kept once, used by every deck.

A design system is a DTCG 2025.10 token file (``design-systems/<name>/
design.tokens.json``, https://www.designtokens.org/tr/2025.10/format/) with
the slide-only values under ``$extensions["dev.slide-forge"]``. A *format*
(``formats/<name>.json``) is the kind of deck -- read-alone consulting or
presented -- and carries no colour. A template names one of each:

    "designSystem": "consulting-navy",
    "format": "consulting"

and `compile_template` turns the three into the keys the engine already
reads (``colors``, ``style``, ``chrome``, ``textStyles``, ``drawText``,
``pageNumber``). Nothing that draws has to know design systems exist.

Which side is the truth depends on the template (references/design-system.md):

- a **create-mode** template (no master; blank, consulting) takes its theme
  colours and faces from the design system;
- a **copy-mode** template (a corporate master) keeps the master's theme and
  title faces -- the engine never writes into a master -- and the design
  system governs only what the engine draws: figures, drawn text, furniture.

Token layout::

    color.role.<name>         primary, title, text, muted, page, surface,
                              surfaceAlt, border, highlight, label, positive,
                              negative, info, warning, primaryDark
    color.series.categorical  1..n: series that must be told apart
    color.series.sequential   1..n: one hue, dark to pale
    font.heading.<lang>       fontFamily per label language ("default" too)
    font.body.<lang>
    font.mono
    $extensions.dev.slide-forge.size   pt sizes (DTCG dimensions are px/rem)
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
from colors import contrast_ratio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS_ROOT = os.path.join(ROOT, "design-systems")
FORMAT_ROOT = os.path.join(ROOT, "formats")
EXT = "dev.slide-forge"
TOKEN_FILE = "design.tokens.json"

# Colour roles and what they paint: references/design-system.md §Roles;
# the role -> Palette attribute table is colors._ROLE_ATTR
# Theme slots a create-mode template derives from roles
THEME_SLOTS = {
    "dark1": "text", "dark2": "muted", "light1": "page", "light2": "surfaceAlt",
    "accent1": "positive", "accent2": "negative", "accent3": "info",
    "accent4": "warning", "accent5": "primary", "accent6": "secondary",
}
REQUIRED_ROLES = ("primary", "text", "muted", "page")

register({
    "design system '{name}' not found (looked in {path})":
        "デザインシステム '{name}' が見つかりません（{path}）",
    "format '{name}' not found (looked in {path})":
        "フォーマット '{name}' が見つかりません（{path}）",
    "unresolved reference {ref} in {where}":
        "{where} の参照 {ref} を解決できません",
    "circular reference at {where}": "{where} で参照が循環しています",
    "{where}: not a colour: {value!r}": "{where}: 色ではありません: {value!r}",
    "role '{role}' is missing": "役割 '{role}' がありません",
    "{a} on {b}: contrast {ratio:.2f}:1 is below {need}:1":
        "{a} を {b} の上に置くとコントラストが {ratio:.2f}:1 で、基準 {need}:1 に届きません",
    "series {i} and {j} are hard to tell apart for {kind} colour vision "
    "(ΔE {d:.1f} < {need})":
        "系列 {i} と {j} は {kind} の色覚で見分けにくい（ΔE {d:.1f} < {need}）",
    "font '{font}' is not in the Slides font menu list of this design system; "
    "check it in Slides and add it to slidesFontMenu":
        "書体 '{font}' がこのデザインシステムの slidesFontMenu にありません。"
        "Slides のフォントメニューで選べることを確かめてから追加してください",
    "font '{font}' has no Japanese glyphs; set font.body.ja":
        "書体 '{font}' には日本語の字形がありません。font.body.ja を設定してください",
    "{key}: template {got} / design system {want}":
        "{key}: テンプレート {got} / デザインシステム {want}",
})

# Faces known to carry no Japanese glyphs: a Japanese deck set in one of
# them gets whatever Slides substitutes
LATIN_ONLY = {"Arial", "Helvetica", "Montserrat", "Roboto", "Inter",
              "Open Sans", "Lato", "Poppins", "Source Sans Pro", "Georgia"}


# ---------- Reading tokens ----------

def _path_for(name: str, root: str, filename: str | None) -> str:
    if os.path.sep in name or name.endswith(".json"):
        return name if os.path.isabs(name) else os.path.join(ROOT, name)
    return os.path.join(root, name, filename) if filename else \
        os.path.join(root, f"{name}.json")


def load_tokens(name: str) -> dict:
    path = _path_for(name, DS_ROOT, TOKEN_FILE)
    if not os.path.exists(path):
        raise FileNotFoundError(t("design system '{name}' not found (looked in "
                                  "{path})", name=name, path=os.path.relpath(path, ROOT)))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_format(name: str) -> dict:
    path = _path_for(name, FORMAT_ROOT, None)
    if not os.path.exists(path):
        raise FileNotFoundError(t("format '{name}' not found (looked in {path})",
                                  name=name, path=os.path.relpath(path, ROOT)))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _get(tokens: dict, dotted: str):
    node = tokens
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


_REF = re.compile(r"^\{([^{}]+)\}$")


def _resolve_value(tokens: dict, value, where: str, seen: tuple = ()):
    """Follow "{a.b}" and {"$ref": "#/a/b/$value"} references to a value."""
    if isinstance(value, str):
        m = _REF.match(value.strip())
        if m:
            ref = m.group(1)
            if ref in seen:
                raise ValueError(t("circular reference at {where}", where=where))
            target = _get(tokens, ref)
            if not isinstance(target, dict) or "$value" not in target:
                raise ValueError(t("unresolved reference {ref} in {where}",
                                   ref=value, where=where))
            return _resolve_value(tokens, target["$value"], ref, seen + (ref,))
        return value
    if isinstance(value, dict) and "$ref" in value:
        ptr = str(value["$ref"])
        if not ptr.startswith("#/"):
            raise ValueError(t("unresolved reference {ref} in {where}",
                               ref=ptr, where=where))
        node = tokens
        for part in ptr[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(node, list) and part.isdigit():
                node = node[int(part)]
            elif isinstance(node, dict) and part in node:
                node = node[part]
            else:
                raise ValueError(t("unresolved reference {ref} in {where}",
                                   ref=ptr, where=where))
        return _resolve_value(tokens, node, where, seen + (ptr,))
    return value


def to_hex(value, where: str = "") -> str:
    """A DTCG colour value -> "#RRGGBB".

    Takes the 2025.10 object (``hex``, or ``srgb`` ``components`` 0..1) and,
    for hand-written files, a plain "#RRGGBB" string.
    """
    if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return value.upper()
    if isinstance(value, dict):
        hx = value.get("hex")
        if isinstance(hx, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", hx):
            return hx.upper()
        comps = value.get("components")
        if value.get("colorSpace", "srgb") == "srgb" and isinstance(comps, list) \
                and len(comps) == 3 and all(isinstance(c, (int, float)) for c in comps):
            return "#%02X%02X%02X" % tuple(
                max(0, min(255, round(c * 255))) for c in comps)
    raise ValueError(t("{where}: not a colour: {value!r}", where=where, value=value))


def color_token(hex_color: str) -> dict:
    """"#RRGGBB" -> the DTCG 2025.10 colour object."""
    h = hex_color.lstrip("#")
    comps = [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]
    return {"colorSpace": "srgb", "components": comps, "hex": "#" + h.upper()}


class DesignSystem:
    """A token file, resolved: roles, series, faces and sizes."""

    def __init__(self, tokens: dict, name: str = ""):
        self.tokens = tokens
        self.name = name or tokens.get("$extensions", {}).get(EXT, {}).get("name", "")
        self.roles: dict[str, str] = {}
        for role, node in (_get(tokens, "color.role") or {}).items():
            if role.startswith("$") or not isinstance(node, dict) or "$value" not in node:
                continue
            where = f"color.role.{role}"
            self.roles[role] = to_hex(_resolve_value(tokens, node["$value"], where), where)
        self.categorical = self._series("categorical")
        self.sequential = self._series("sequential")
        self.fonts = {
            slot: self._fonts(slot) for slot in ("heading", "body")}
        mono = _get(tokens, "font.mono")
        self.mono = (_resolve_value(tokens, mono["$value"], "font.mono")
                     if isinstance(mono, dict) and "$value" in mono else None)
        ext = (tokens.get("$extensions") or {}).get(EXT) or {}
        self.sizes: dict = dict(ext.get("size") or {})
        self.font_menu: list[str] = list(ext.get("slidesFontMenu") or [])

    def _series(self, kind: str) -> list[str]:
        group = _get(self.tokens, f"color.series.{kind}") or {}
        keys = sorted((k for k in group if not k.startswith("$")),
                      key=lambda k: (not k.isdigit(), int(k) if k.isdigit() else 0, k))
        out = []
        for k in keys:
            node = group[k]
            where = f"color.series.{kind}.{k}"
            out.append(to_hex(_resolve_value(self.tokens, node["$value"], where), where))
        return out

    def _fonts(self, slot: str) -> dict[str, str]:
        group = _get(self.tokens, f"font.{slot}")
        if isinstance(group, dict) and "$value" in group:
            return {"default": _font_name(_resolve_value(self.tokens, group["$value"],
                                                         f"font.{slot}"))}
        out = {}
        for lang, node in (group or {}).items():
            if lang.startswith("$") or not isinstance(node, dict) or "$value" not in node:
                continue
            out[lang] = _font_name(_resolve_value(self.tokens, node["$value"],
                                                  f"font.{slot}.{lang}"))
        return out

    def font(self, slot: str, lang: str | None = None) -> str | None:
        faces = self.fonts.get(slot) or {}
        return faces.get(lang or "") or faces.get("default") or \
            next(iter(faces.values()), None)


def _font_name(value) -> str:
    """DTCG fontFamily is a name or a fallback list; Slides takes one name."""
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value)


def load(name: str) -> DesignSystem:
    return DesignSystem(load_tokens(name), name=os.path.basename(name))


# ---------- Compiling into a template ----------

def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def compile_template(template: dict) -> dict:
    """A template with its design system and format folded in.

    A template that names neither comes back unchanged (the same object), so
    a deck on an unbound template renders exactly as before. Idempotent: a
    compiled template carries "$compiled" and is returned as is.
    """
    if template.get("$compiled") or not (
            template.get("designSystem") or template.get("format")):
        return template
    out = copy.deepcopy(template)
    fmt_name = template.get("format")
    if fmt_name:
        fmt = load_format(fmt_name)
        # The template's own keys are the more specific: they win
        keys = ("style", "chrome", "pageNumber", "slideTemplates")
        own = {k: v for k, v in out.items() if k in keys}
        for key in keys:
            if key in fmt:
                out[key] = _merge(fmt[key], own.get(key) or {})
    ds_name = template.get("designSystem")
    if ds_name:
        apply_design_system(out, load(ds_name))
    out["$compiled"] = True
    return out


def apply_design_system(template: dict, ds: DesignSystem) -> None:
    """Fold a design system into a template, in place."""
    create = template.get("generationMode") == "create"
    style = template.setdefault("style", {})
    if ds.roles:
        style["roles"] = dict(ds.roles)
    if ds.categorical:
        style["categorical"] = list(ds.categorical)
    if ds.sequential:
        style["scale"] = list(ds.sequential)
    if "highlight" in ds.roles:
        style["highlight"] = ds.roles["highlight"]
    body = ds.fonts.get("body") or {}
    if body:
        style["fonts"] = dict(body)
    if ds.mono:
        style["monoFont"] = ds.mono
    if not create:
        # A master's theme and title faces are the master's (never written)
        return
    colors = template.setdefault("colors", {})
    for slot, role in THEME_SLOTS.items():
        value = ds.roles.get(role) or (ds.roles.get("primary") if slot == "accent6" else None)
        if value:
            colors[slot] = value
    heading = ds.font("heading")
    body_face = ds.font("body")
    for layout in (template.get("layouts") or {}).values():
        for slot, ts in (layout.get("textStyles") or {}).items():
            face = heading if slot == "title" else body_face
            if face:
                ts["fontFamily"] = face
        for slot, dt in (layout.get("drawText") or {}).items():
            if slot == "title" and "title" in ds.roles:
                dt["color"] = ds.roles["title"]
    pn = template.get("pageNumber")
    if isinstance(pn, dict) and ds.sizes.get("pageNumber"):
        pn["fontSize"] = ds.sizes["pageNumber"]


# ---------- Validation ----------

# Simulation matrices for dichromacy in linear sRGB (Viénot, Brettel &
# Mollon 1999), and CIE76 ΔE in Lab
_CVD = {
    "protan": ((0.11238, 0.88762, 0.0), (0.11238, 0.88762, 0.0),
               (0.00401, -0.00401, 1.0)),
    "deutan": ((0.29275, 0.70725, 0.0), (0.29275, 0.70725, 0.0),
               (-0.02234, 0.02234, 1.0)),
}
CVD_MIN_DE = 10.0


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rgb_lin(hex_color: str) -> tuple:
    h = hex_color.lstrip("#")
    return tuple(_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def _lab(rgb: tuple) -> tuple:
    r, g, b = rgb
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(v):
        return v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a: str, b: str, kind: str | None = None) -> float:
    ra, rb = _rgb_lin(a), _rgb_lin(b)
    if kind:
        m = _CVD[kind]
        ra = tuple(sum(m[i][j] * ra[j] for j in range(3)) for i in range(3))
        rb = tuple(sum(m[i][j] * rb[j] for j in range(3)) for i in range(3))
    la, lb = _lab(ra), _lab(rb)
    return math.sqrt(sum((p - q) ** 2 for p, q in zip(la, lb)))


def validate(ds: DesignSystem) -> tuple[list[str], list[str]]:
    """(errors, warnings). Errors make text unreadable or a role missing."""
    errors: list[str] = []
    warnings: list[str] = []
    for role in REQUIRED_ROLES:
        if role not in ds.roles:
            errors.append(t("role '{role}' is missing", role=role))
    page = ds.roles.get("page", "#FFFFFF")
    for role, need, bucket in (("text", 4.5, errors), ("title", 4.5, errors),
                               ("muted", 4.5, warnings), ("label", 3.0, warnings),
                               ("primary", 3.0, warnings),
                               ("highlight", 3.0, warnings)):
        if role in ds.roles:
            r = contrast_ratio(ds.roles[role], page)
            if r < need:
                bucket.append(t("{a} on {b}: contrast {ratio:.2f}:1 is below "
                                "{need}:1", a=role, b="page", ratio=r, need=need))
    cat = ds.categorical
    for i in range(len(cat) - 1):
        for kind in ("protan", "deutan"):
            d = delta_e(cat[i], cat[i + 1], kind)
            if d < CVD_MIN_DE:
                warnings.append(t(
                    "series {i} and {j} are hard to tell apart for {kind} colour "
                    "vision (ΔE {d:.1f} < {need})", i=i + 1, j=i + 2, kind=kind,
                    d=d, need=CVD_MIN_DE))
    faces = {f for slot in ds.fonts.values() for f in slot.values()}
    if ds.mono:
        faces.add(ds.mono)
    for face in sorted(faces):
        if ds.font_menu and face not in ds.font_menu:
            warnings.append(t(
                "font '{font}' is not in the Slides font menu list of this design "
                "system; check it in Slides and add it to slidesFontMenu", font=face))
    body = ds.fonts.get("body") or {}
    ja = body.get("ja") or body.get("default")
    if ja in LATIN_ONLY:
        warnings.append(t("font '{font}' has no Japanese glyphs; set font.body.ja",
                          font=ja))
    return errors, warnings


# ---------- Creating, exporting, drift ----------

def tokens_from(roles: dict, *, categorical=(), sequential=(), heading=None,
                body=None, mono=None, sizes=None, font_menu=None, name="",
                description="") -> dict:
    """Build a DTCG token file from plain values."""
    def faces(spec):
        if isinstance(spec, dict):
            return {lang: {"$value": f} for lang, f in spec.items()}
        return {"default": {"$value": spec}}
    tokens: dict = {"$description": description} if description else {}
    tokens["color"] = {
        "$type": "color",
        "role": {r: {"$value": color_token(v)} for r, v in roles.items()},
    }
    series = {}
    if categorical:
        series["categorical"] = {str(i + 1): {"$value": color_token(c)}
                                 for i, c in enumerate(categorical)}
    if sequential:
        series["sequential"] = {str(i + 1): {"$value": color_token(c)}
                                for i, c in enumerate(sequential)}
    if series:
        tokens["color"]["series"] = series
    font: dict = {"$type": "fontFamily"}
    if heading:
        font["heading"] = faces(heading)
    if body:
        font["body"] = faces(body)
    if mono:
        font["mono"] = {"$value": mono}
    tokens["font"] = font
    ext = {"name": name} if name else {}
    if sizes:
        ext["size"] = sizes
    if font_menu:
        ext["slidesFontMenu"] = list(font_menu)
    tokens["$extensions"] = {EXT: ext}
    return tokens


def from_template(template: dict, name: str) -> dict:
    """Extract a design system from a registered template (its theme colours
    and faces). The master stays the truth; this records what it holds."""
    c = template.get("colors") or {}
    roles = {role: c[slot] for slot, role in THEME_SLOTS.items() if slot in c}
    # accent6 is only worth a role when it is not the primary again
    if roles.get("secondary", "").upper() == roles.get("primary", "").upper():
        roles.pop("secondary", None)
    faces: dict[str, set] = {"title": set(), "body": set()}
    for layout in (template.get("layouts") or {}).values():
        for slot, ts in (layout.get("textStyles") or {}).items():
            f = ts.get("fontFamily")
            if f:
                faces["title" if slot == "title" else "body"].add(f)
    body = _by_language(faces["body"] or faces["title"])
    heading = _by_language(faces["title"]) or body
    return tokens_from(
        {k: v.upper() for k, v in roles.items()},
        heading=heading, body=body, name=name,
        font_menu=sorted({f for s in faces.values() for f in s}),
        description=f"Extracted from templates/{template.get('name', name)}.json")


def _by_language(faces: set) -> dict | str | None:
    """A master that sets Latin text in one face and Japanese in another
    (Arial + Noto Sans JP) becomes {ja, en, default}; one face stays one."""
    if not faces:
        return None
    latin = sorted(f for f in faces if f in LATIN_ONLY)
    cjk = sorted(f for f in faces if f not in LATIN_ONLY)
    if latin and cjk:
        return {"ja": cjk[0], "en": latin[0], "default": cjk[0]}
    return sorted(faces)[0]


def from_brand(brand_spec: dict, name: str) -> dict:
    """A template-forge brand spec (templates/presets/*.json) as tokens."""
    b = brand_spec.get("brand", brand_spec)
    c = b.get("colors") or {}
    f = b.get("fonts") or {}
    roles = {
        "primary": c.get("primary"), "primaryDark": c.get("primaryDark"),
        "highlight": c.get("accent"), "page": c.get("background"),
        "surfaceAlt": c.get("backgroundAlt"), "title": c.get("textTitle"),
        "text": c.get("textBody"), "muted": c.get("textMuted"),
        "onDark": c.get("textOnDark"),
    }
    roles = {k: v.upper() for k, v in roles.items() if v}
    return tokens_from(roles, heading=f.get("heading"), body=f.get("body"),
                       name=name, font_menu=sorted({x for x in f.values() if x}),
                       description=f"Imported from a template-forge brand spec")


def from_theme(theme: dict, name: str) -> dict:
    """A legacy templates/themes/*.json file as tokens.

    The semantic aliases become roles; fonts, sizes, table and PPTX settings
    move under $extensions so nothing the old file held is lost.
    """
    c = {k: v for k, v in (theme.get("colors") or {}).items()
         if not k.startswith("__") and isinstance(v, str) and v.startswith("#")}
    pick = {
        "primary": c.get("primary") or c.get("accent5"),
        "primaryDark": c.get("primaryDark"), "title": c.get("textTitle"),
        "text": c.get("dark1"), "muted": c.get("textMuted") or c.get("dark2"),
        "page": c.get("background") or c.get("light1"),
        "surfaceAlt": c.get("backgroundAlt") or c.get("light2"),
        "surface": c.get("surfaceLight"), "border": c.get("border"),
        "highlight": c.get("accent4"), "positive": c.get("accent1"),
        "negative": c.get("accent2"), "info": c.get("accent3"),
        "warning": c.get("warning") or c.get("accent4"),
        "onDark": c.get("textOnDark"),
    }
    roles = {k: v.upper() for k, v in pick.items() if v}
    chart = [c[k] for k in sorted(c) if re.fullmatch(r"chart\d+", k)]
    f = theme.get("fonts") or {}
    body = {"ja": f.get("fontFaceBody"), "en": f.get("fontFaceEn")}
    body = {k: v for k, v in body.items() if v}
    if body:
        body["default"] = body.get("ja") or body.get("en")
    sizes = {k: v for k, v in (theme.get("fontSizes") or {}).items()
             if isinstance(v, (int, float))}

    def hexes(block):
        # tableStyle / borders name colours by alias: resolve them to hex
        if isinstance(block, dict):
            return {k: hexes(v) for k, v in block.items() if not str(k).startswith("__")}
        return c.get(block, block) if isinstance(block, str) else block
    tokens = tokens_from(
        roles, categorical=[x.upper() for x in chart], heading=f.get("fontFaceTitle"),
        body=body or None, mono=f.get("fontFaceMono"), sizes=sizes, name=name,
        font_menu=sorted({x for x in (f.get("fontFaceTitle"), f.get("fontFaceBody"),
                                      f.get("fontFaceEn"), f.get("fontFaceMono")) if x}),
        description=theme.get("description") or theme.get("displayName") or "")
    ext = tokens["$extensions"][EXT]
    for key in ("tableStyle", "borders", "lineSpacing", "fontWeights"):
        if theme.get(key):
            ext[key] = hexes(theme[key])
    for key in ("pptxScheme", "pptxFonts"):
        if theme.get(key):
            ext[key] = {k: v for k, v in theme[key].items() if not k.startswith("__")}
    ext["migratedFrom"] = f"templates/themes/{theme.get('name', name)}.json"
    return tokens


def export_dtcg(ds: DesignSystem) -> dict:
    """The design system with every reference resolved: for tools that do
    not follow aliases (a Figma import, say)."""
    out = tokens_from(ds.roles, categorical=ds.categorical,
                      sequential=ds.sequential, heading=ds.fonts.get("heading"),
                      body=ds.fonts.get("body"), mono=ds.mono, sizes=ds.sizes,
                      font_menu=ds.font_menu, name=ds.name,
                      description=ds.tokens.get("$description", ""))
    return out


def drift(template: dict, ds: DesignSystem) -> list[str]:
    """Where a template's own theme and faces disagree with a design system.

    For a master this says the extracted design system is stale (or the
    master changed); for a create-mode template, that a hand edit bypassed
    the design system.
    """
    out = []
    c = template.get("colors") or {}
    for slot, role in THEME_SLOTS.items():
        if role in ds.roles and slot in c and c[slot].upper() != ds.roles[role]:
            out.append(t("{key}: template {got} / design system {want}",
                         key=f"colors.{slot} ({role})", got=c[slot].upper(),
                         want=ds.roles[role]))
    heading = set((ds.fonts.get("heading") or {}).values())
    body = set((ds.fonts.get("body") or {}).values())
    seen = set()
    for lname, layout in (template.get("layouts") or {}).items():
        for slot, ts in (layout.get("textStyles") or {}).items():
            allowed = heading if slot == "title" else body
            want = " / ".join(sorted(allowed))
            got = ts.get("fontFamily")
            if allowed and got and got not in allowed and (slot, got) not in seen:
                seen.add((slot, got))
                out.append(t("{key}: template {got} / design system {want}",
                             key=f"layouts.*.textStyles.{slot}", got=got, want=want))
    return out


def _ink(fill: str, ds: DesignSystem) -> str:
    """The text colour that reads best on a swatch: the design system's text
    or white, whichever has the higher contrast."""
    dark = ds.roles.get("text", "#0F172A")
    return dark if contrast_ratio(dark, fill) >= contrast_ratio("#FFFFFF", fill) \
        else "#FFFFFF"


def specimen_spec(ds_name: str, lang: str = "ja") -> dict:
    """A three-page spec showing the design system: colours, type, parts."""
    ds = load(ds_name)
    en = lang == "en"
    rows = [[r, hx, f"{contrast_ratio(hx, ds.roles.get('page', '#FFFFFF')):.1f}:1"]
            for r, hx in ds.roles.items()]
    cat = ds.categorical or []
    seq = ds.sequential or []
    return {
        "title": f"Design system specimen: {ds_name}",
        "lang": lang,
        "slides": [
            {"layout": "TITLE_ONLY",
             "textOnly": "a specimen shows the swatches and faces themselves",
             "title": ("Colour roles and contrast on the page" if en
                       else "色の役割と、ページ上のコントラスト"),
             "figures": [
                 *[{"type": "box", "x": 0.5 + (i % 5) * 1.82, "y": 1.4 + (i // 5) * 0.8,
                    "w": 1.7, "h": 0.66, "fill": hx, "size": 8,
                    "stroke": ds.roles.get("muted", "#6B7280"), "stroke_weight": 0.5,
                    "color": _ink(hx, ds),
                    "text": f"{role}\n{hx} · {ratio}"}
                   for i, (role, hx, ratio) in enumerate(rows[:20])],
                 {"type": "source_note", "x": 0.5, "y": 4.96, "w": 8, "rule": False,
                  "notes": [f"design-systems/{ds_name}/design.tokens.json"],
                  "source": "design system"}]},
            {"layout": "TITLE_ONLY",
             "title": ("Series: categorical and sequential" if en
                       else "系列の配色: 区別用と濃淡"),
             "figures": [
                 *([{"type": "vbars_grouped", "x": 0.5, "y": 1.4, "w": 4.3, "h": 3.2,
                     "categories": ["A", "B", "C"],
                     "series": [[f"S{i + 1}", [3 + i, 5 - i % 3, 4]] for i in range(len(cat))],
                     "colors": cat}] if cat else []),
                 *([{"type": "vbars_stacked", "x": 5.2, "y": 1.4, "w": 4.3, "h": 3.2,
                     "categories": ["A", "B", "C"],
                     "series": [[f"S{i + 1}", [2, 3, 2]] for i in range(len(seq))],
                     "colors": seq}] if seq else []),
                 {"type": "source_note", "x": 0.5, "y": 4.96, "w": 8, "rule": False,
                  "source": "design system"}]},
            {"layout": "TITLE_ONLY",
             "textOnly": "a specimen shows the swatches and faces themselves",
             "title": ("Type: heading, body and notes" if en
                       else "書体: 見出し・本文・注記"),
             "figures": [
                 {"type": "text", "x": 0.5, "y": 1.4, "w": 9, "h": 0.45, "size": 19,
                  "bold": True,
                  "color": ds.roles.get("title") or ds.roles.get("text", "#0F172A"),
                  "font": ds.font("heading", lang),
                  "text": f"heading: {ds.font('heading', lang)} — Aa あア亜 0123"},
                 {"type": "text", "x": 0.5, "y": 2.0, "w": 9, "h": 0.35, "size": 10,
                  "font": ds.font("body", lang),
                  "text": f"body: {ds.font('body', lang)} — The quick brown fox / 本文の見本です 0123"},
                 *([{"type": "text", "x": 0.5, "y": 2.9, "w": 9, "h": 0.3, "size": 9,
                     "font": ds.mono, "text": f"mono: {ds.mono} — let total = 0x2A; // 0123"}]
                   if ds.mono else []),
                 {"type": "text", "x": 0.5, "y": 2.45, "w": 9, "h": 0.3, "size": 7.5,
                  "font": ds.font("body", lang),
                  "color": ds.roles.get("muted", "#6B7280"), "text": "Notes 7.5pt — 1. 注記の見本 / Source: 出典の見本"},
                 {"type": "source_note", "x": 0.5, "y": 4.96, "w": 8, "rule": False,
                  "source": "design system"}]},
        ],
    }


def drawio_styles(ds: DesignSystem, lang: str = "ja") -> dict[str, str]:
    """draw.io style strings for the roles a diagram needs.

    A diagram drawn for a deck uses these instead of draw.io's default blue
    and grey, so it reads as part of the deck.
    """
    from colors import lighten, readable_on
    r = ds.roles
    primary = r.get("primary", "#2673BB")
    text = r.get("text", "#0F172A")
    muted = r.get("muted", "#6B7280")
    face = ds.font("body", lang) or "Noto Sans JP"
    base = f"fontFamily={face};fontColor={text};"
    accent = r.get("highlight", primary)
    return {
        "node": base + f"rounded=1;whiteSpace=wrap;fillColor={r.get('page', '#FFFFFF')};"
                       f"strokeColor={primary};",
        "nodePrimary": f"fontFamily={face};rounded=1;whiteSpace=wrap;fillColor={primary};"
                       f"strokeColor={primary};fontColor={readable_on(primary)};",
        "nodeAccent": f"fontFamily={face};rounded=1;whiteSpace=wrap;fillColor={accent};"
                      f"strokeColor={accent};fontColor={readable_on(accent)};",
        "group": base + f"rounded=0;fillColor={r.get('surface', lighten(primary, 0.92))};"
                        f"strokeColor={r.get('border', lighten(primary, 0.65))};"
                        "dashed=1;verticalAlign=top;align=left;spacingLeft=6;",
        "edge": f"endArrow=block;endFill=1;strokeColor={muted};fontFamily={face};"
                f"fontColor={muted};",
        "label": f"text;fontFamily={face};fontColor={muted};",
        "series": ",".join(ds.categorical or ds.sequential),
    }


# ---------- CLI ----------

def _write(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _template(path: str) -> dict:
    with open(path if os.path.isabs(path) else os.path.join(ROOT, path),
              encoding="utf-8") as f:
        return json.load(f)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=t("Create, check and bind design systems"))
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("name")
    src = c.add_mutually_exclusive_group(required=True)
    src.add_argument("--from-template")
    src.add_argument("--from-brand")
    src.add_argument("--from-theme")
    src.add_argument("--import", dest="import_path")
    c.add_argument("--force", action="store_true")
    v = sub.add_parser("validate")
    v.add_argument("name")
    b = sub.add_parser("bind")
    b.add_argument("--template", required=True)
    b.add_argument("--ds")
    b.add_argument("--format")
    d = sub.add_parser("drift")
    d.add_argument("--template", required=True)
    d.add_argument("--ds")
    s = sub.add_parser("specimen")
    s.add_argument("name")
    s.add_argument("--lang", default="ja")
    s.add_argument("--out", required=True)
    e = sub.add_parser("export")
    e.add_argument("name")
    e.add_argument("--out", required=True)
    dw = sub.add_parser("drawio")
    dw.add_argument("name")
    dw.add_argument("--lang", default="ja")
    sub.add_parser("list")
    args = p.parse_args(argv)

    if args.cmd == "list":
        for n in sorted(os.listdir(DS_ROOT)) if os.path.isdir(DS_ROOT) else []:
            if os.path.exists(os.path.join(DS_ROOT, n, TOKEN_FILE)):
                ds = load(n)
                print(f"{n:22} {ds.tokens.get('$description', '')}")
        return 0
    if args.cmd == "create":
        dest = os.path.join(DS_ROOT, args.name, TOKEN_FILE)
        if os.path.exists(dest) and not args.force:
            print(f"ERROR: {os.path.relpath(dest, ROOT)} exists (--force to replace)",
                  file=sys.stderr)
            return 1
        if args.from_template:
            tokens = from_template(_template(args.from_template), args.name)
        elif args.from_brand:
            tokens = from_brand(_template(args.from_brand), args.name)
        elif args.from_theme:
            tokens = from_theme(_template(args.from_theme), args.name)
        else:
            tokens = _template(args.import_path)
            DesignSystem(tokens)     # fails here on a file that does not resolve
        _write(dest, tokens)
        print(f"created {os.path.relpath(dest, ROOT)}")
        args.cmd = "validate"
    if args.cmd == "validate":
        errors, warnings = validate(load(args.name))
        for m in errors:
            print(f"  ERROR: {m}")
        for m in warnings:
            print(f"  warning: {m}")
        print(f"{args.name}: {len(errors)} errors, {len(warnings)} warnings")
        return 1 if errors else 0
    if args.cmd == "bind":
        path = args.template
        tpl = _template(path)
        if args.ds:
            load(args.ds)
            tpl["designSystem"] = args.ds
        if args.format:
            load_format(args.format)
            tpl["format"] = args.format
        _write(path if os.path.isabs(path) else os.path.join(ROOT, path), tpl)
        print(f"bound {path}: designSystem={tpl.get('designSystem')} "
              f"format={tpl.get('format')}")
        return 0
    if args.cmd == "drift":
        tpl = _template(args.template)
        name = args.ds or tpl.get("designSystem")
        if not name:
            print("ERROR: no --ds and the template names no designSystem",
                  file=sys.stderr)
            return 1
        diffs = drift(tpl, load(name))
        for m in diffs:
            print(f"  {m}")
        print(f"{args.template} vs {name}: {len(diffs)} differences")
        return 1 if diffs else 0
    if args.cmd == "specimen":
        _write(os.path.abspath(args.out), specimen_spec(args.name, args.lang))
        print(f"specimen spec -> {args.out}")
        return 0
    if args.cmd == "drawio":
        print(json.dumps(drawio_styles(load(args.name), args.lang), indent=2,
                         ensure_ascii=False))
        return 0
    if args.cmd == "export":
        _write(os.path.abspath(args.out), export_dtcg(load(args.name)))
        print(f"DTCG -> {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
