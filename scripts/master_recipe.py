#!/usr/bin/env python3
"""Build a Google Slides master from a recipe kept in the repository.

The Slides API cannot create masters, layouts or placeholders, so a master that
lives only in someone's Drive cannot be rebuilt by anyone else. This keeps the
master as a recipe -- theme colours and fonts, the master's decorations, every
layout's placeholders and shapes, in inches -- and writes it out as a .pptx,
which Drive converts into a real Google Slides master on upload.

    # 1. Read a deck's master and layouts into a recipe (no slides, no IDs)
    .venv/bin/python scripts/master_recipe.py extract <deck URL or ID> \\
        --name scalar-technical --logo assets/scalar/logos/scalar-logo-horizontal.png

    # 2. Write the .pptx, and with --upload turn it into a Google Slides master
    .venv/bin/python scripts/master_recipe.py build --recipe templates/recipes/scalar-technical.json \\
        [--upload [--folder <URL or ID>]]

    # 3. Point the templates that use it at the new deck. Their roles, notes,
    #    colours and page-number style stay; IDs and geometry are re-read
    .venv/bin/python scripts/master_recipe.py register <new ID> \
        --template templates/scalar-technical.json \
        --template templates/consulting-scalar-technical.json

Build, upload and register in one go:

    .venv/bin/python scripts/master_recipe.py build --recipe templates/recipes/scalar-technical.json \
        --upload --folder <URL or ID> --register templates/scalar-technical.json \
        --register templates/consulting-scalar-technical.json

The recipe never records where it was read from: the source deck may be
internal. Images are referenced by repository path (`--logo`), never embedded
from the source. Slide content is not read at all.

Recipe shape (all lengths in inches, colours #RRGGBB):

    {"name", "displayName", "page": {"w", "h"},
     "theme": {"colors": {"dk1".."folHlink"}, "fonts": {"major", "minor"}},
     "images": {"logo": "assets/...png"},
     "master": {"background", "elements": [...]},
     "layouts": [{"name", "showMaster": bool, "elements": [...]}]}

    element: {"kind": "title"|"body"|"sldNum"|"text"|"rect"|"roundRect"|"image"|"line",
              "x", "y", "w", "h", "fill", "outline": {"color", "weight", "dash"},
              "text", "font": {"face", "size", "bold", "color"}, "align": "l"|"ctr"|"r",
              "anchor": "t"|"ctr"|"b", "lineSpacing": 110, "image": "logo"}
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = Path(__file__).resolve().parents[1]
RECIPES = ROOT / "templates" / "recipes"
EMU = 914400
# Text-frame insets of masters drawn in Slides: none (measured against a probe deck)
INSET = (0.0, 0.0, 0.0, 0.0)

THEME_KEYS = {"DARK1": "dk1", "LIGHT1": "lt1", "DARK2": "dk2", "LIGHT2": "lt2",
              "ACCENT1": "accent1", "ACCENT2": "accent2", "ACCENT3": "accent3",
              "ACCENT4": "accent4", "ACCENT5": "accent5", "ACCENT6": "accent6",
              "HYPERLINK": "hlink", "FOLLOWED_HYPERLINK": "folHlink"}
ALIGN = {"START": "l", "CENTER": "ctr", "END": "r", "JUSTIFIED": "just"}
ANCHOR = {"TOP": "t", "MIDDLE": "ctr", "BOTTOM": "b"}


# --------------------------------------------------------------------------
# extract
# --------------------------------------------------------------------------

def _hex(rgb: dict | None) -> str | None:
    if rgb is None:
        return None
    return "#%02X%02X%02X" % tuple(round(rgb.get(k, 0) * 255) for k in ("red", "green", "blue"))


def _color(c: dict | None) -> str | None:
    """#RRGGBB from a Slides OptionalColor/OpaqueColor/Color, if it is an RGB colour."""
    if not c:
        return None
    c = c.get("opaqueColor", c)
    c = c.get("color", c) if "rgbColor" not in c else c
    return _hex(c.get("rgbColor")) if isinstance(c, dict) and "rgbColor" in c else None


def _box(el: dict) -> dict:
    t, s = el.get("transform", {}), el.get("size", {})
    w = s.get("width", {}).get("magnitude", 0) * t.get("scaleX", 1) / EMU
    h = s.get("height", {}).get("magnitude", 0) * t.get("scaleY", 1) / EMU
    return {"x": round(t.get("translateX", 0) / EMU, 4), "y": round(t.get("translateY", 0) / EMU, 4),
            "w": round(w, 4), "h": round(h, 4)}


def _last_run(shape: dict) -> dict | None:
    runs = [te for te in shape.get("text", {}).get("textElements", [])
            if "textRun" in te or "autoText" in te]
    has_real = any(te.get("autoText") or te["textRun"].get("content", "").strip() for te in runs)
    return None if has_real else (runs[0] if runs else None)


def _text_style(shape: dict) -> dict:
    out: dict = {}
    for te in shape.get("text", {}).get("textElements", []):
        if "paragraphMarker" in te and "align" not in out:
            ps = te["paragraphMarker"].get("style", {})
            if ps.get("alignment"):
                out["align"] = ALIGN.get(ps["alignment"], "l")
            if ps.get("lineSpacing"):
                out["lineSpacing"] = ps["lineSpacing"]
        run = te.get("autoText") or te.get("textRun")
        # A run of real text (or the page-number field) carries the style the
        # page shows; the trailing newline run keeps Slides' Arial 14 default
        if run and "font" not in out and (te.get("autoText") or run.get("content", "").strip()
                                          or te is _last_run(shape)):
            st = run.get("style", {})
            font = {k: v for k, v in {
                "face": st.get("fontFamily"),
                "size": (st.get("fontSize") or {}).get("magnitude"),
                "bold": st.get("bold"),
                "color": _color(st.get("foregroundColor")),
            }.items() if v is not None}
            if font:
                out["font"] = font
    return out


def _element(el: dict, image_names: dict) -> dict | None:
    box = _box(el)
    if "image" in el:
        return {"kind": "image", **box, "image": image_names.get("default", "logo")}
    if "line" in el:
        lp = el["line"].get("lineProperties", {})
        return {"kind": "line", **box, "outline": {
            "color": _color(lp.get("lineFill", {}).get("solidFill", {}).get("color")),
            "weight": (lp.get("weight") or {}).get("magnitude", 9525) / 12700}}
    if "shape" not in el:
        return None
    sh = el["shape"]
    ph = (sh.get("placeholder") or {}).get("type")
    kind = {"TITLE": "title", "CENTERED_TITLE": "title", "BODY": "body", "SUBTITLE": "body",
            "SLIDE_NUMBER": "sldNum"}.get(ph)
    if ph and not kind:
        return None                                   # date/footer placeholders: not used
    st = sh.get("shapeType")
    if not kind:
        kind = {"RECTANGLE": "rect", "ROUND_RECTANGLE": "roundRect"}.get(st, "text")
    sp = sh.get("shapeProperties", {})
    out: dict = {"kind": kind, **box}
    fill = sp.get("shapeBackgroundFill", {})
    if fill.get("propertyState", "RENDERED") == "RENDERED" and _color(fill.get("solidFill")):
        out["fill"] = _color(fill.get("solidFill"))
    ol = sp.get("outline", {})
    if ol.get("propertyState", "RENDERED") == "RENDERED" and ol:
        out["outline"] = {"color": _color(ol.get("outlineFill", {}).get("solidFill")),
                          "weight": (ol.get("weight") or {}).get("magnitude", 9525) / 12700,
                          "dash": ol.get("dashStyle", "SOLID")}
    if sp.get("contentAlignment"):
        out["anchor"] = ANCHOR.get(sp["contentAlignment"], "t")
    text = "".join(te.get("textRun", {}).get("content", "")
                   for te in sh.get("text", {}).get("textElements", [])).strip("\n")
    if kind == "text" and text:
        out["text"] = text
    if kind in ("title", "body", "sldNum", "text"):
        out.update(_text_style(sh))
    if kind in ("rect", "roundRect") and not text:
        out.pop("anchor", None)
    if kind == "text" and not text and "fill" not in out:
        return None
    return out


def extract(deck: str, *, name: str, display: str | None, logo: str | None) -> dict:
    import _auth
    slides, _ = _auth.services()
    pid = re.sub(r".*/d/([^/]+).*", r"\1", deck)
    p = slides.presentations().get(presentationId=pid).execute()
    master = p["masters"][0]
    scheme = {THEME_KEYS[c["type"]]: _hex(c["color"])
              for c in master["pageProperties"].get("colorScheme", {}).get("colors", [])
              if c["type"] in THEME_KEYS}
    faces = [e.get("font", {}).get("face") for e in
             (_element(x, {}) for x in master.get("pageElements", [])) if e]
    face = next((f for f in faces if f), "Arial")
    images = {"default": "logo"}

    def page(pg: dict) -> list[dict]:
        return [e for e in (_element(x, images) for x in pg.get("pageElements", [])) if e]

    layouts = []
    for lay in p["layouts"]:
        els = page(lay)
        # A layout that repeats the master's logo or copyright line draws its
        # own footer (or none): the master's shapes stay hidden on it
        own_footer = any(e["kind"] == "image" or str(e.get("text", "")).startswith("©")
                         for e in els)
        layouts.append({"name": lay["layoutProperties"]["displayName"],
                        "showMaster": not own_footer, "elements": els})
    bg = master["pageProperties"].get("pageBackgroundFill", {}).get("solidFill", {})
    return {
        "name": name,
        "displayName": display or name,
        "page": {"w": round(p["pageSize"]["width"]["magnitude"] / EMU, 4),
                 "h": round(p["pageSize"]["height"]["magnitude"] / EMU, 4)},
        "theme": {"colors": scheme, "fonts": {"major": face, "minor": face}},
        "images": {"logo": logo} if logo else {},
        "master": {"background": _color(bg) or "#FFFFFF", "elements": page(master)},
        "layouts": layouts,
    }


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
DASH = {"SOLID": "solid", "DOT": "sysDot", "DASH": "dash", "DASH_DOT": "dashDot",
        "LONG_DASH": "lgDash", "LONG_DASH_DOT": "lgDashDot"}


def _emu(v: float) -> int:
    return int(round(v * EMU))


def _srgb(c: str) -> str:
    return f'<a:solidFill><a:srgbClr val="{c.lstrip("#").upper()}"/></a:solidFill>'


def _rpr(font: dict, tag: str = "a:defRPr", lang: str = "ja-JP") -> str:
    attrs = f' lang="{lang}"' if tag != "a:defRPr" else ""
    if font.get("size"):
        attrs += f' sz="{int(round(font["size"] * 100))}"'
    if font.get("bold") is not None:
        attrs += f' b="{1 if font["bold"] else 0}"'
    inner = _srgb(font["color"]) if font.get("color") else ""
    if font.get("face"):
        f = escape(font["face"], {'"': "&quot;"})
        inner += f'<a:latin typeface="{f}"/><a:ea typeface="{f}"/><a:cs typeface="{f}"/>'
    return f"<{tag}{attrs}>{inner}</{tag}>"


def _ppr(el: dict, *, level: bool) -> str:
    tag = "a:lvl1pPr" if level else "a:pPr"
    attrs = f' algn="{el.get("align", "l")}"'
    inner = ""
    if el.get("lineSpacing"):
        inner += f'<a:lnSpc><a:spcPct val="{int(el["lineSpacing"] * 1000)}"/></a:lnSpc>'
    inner += '<a:spcBef><a:spcPts val="0"/></a:spcBef><a:buNone/>'
    if level:
        inner += _rpr(el.get("font", {}))
    return f"<{tag}{attrs}>{inner}</{tag}>"


def _xfrm(el: dict) -> str:
    return (f'<a:xfrm><a:off x="{_emu(el["x"])}" y="{_emu(el["y"])}"/>'
            f'<a:ext cx="{_emu(el["w"])}" cy="{_emu(el["h"])}"/></a:xfrm>')


def _sppr(el: dict, geom: str = "rect") -> str:
    out = f'<p:spPr>{_xfrm(el)}<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>'
    out += _srgb(el["fill"]) if el.get("fill") else "<a:noFill/>"
    ol = el.get("outline")
    if ol and ol.get("color"):
        out += (f'<a:ln w="{int(ol.get("weight", 0.75) * 12700)}">{_srgb(ol["color"])}'
                f'<a:prstDash val="{DASH.get(ol.get("dash", "SOLID"), "solid")}"/></a:ln>')
    else:
        out += "<a:ln><a:noFill/></a:ln>"
    return out + "</p:spPr>"


def _body_pr(el: dict) -> str:
    l, t, r, b = (int(v * EMU) for v in el.get("inset", INSET))
    return (f'<a:bodyPr wrap="square" lIns="{l}" tIns="{t}" rIns="{r}" bIns="{b}" '
            f'anchor="{el.get("anchor", "t")}" rtlCol="0"><a:noAutofit/></a:bodyPr>')


def _shape(el: dict, sid: int, ph_idx: dict) -> tuple[str, str | None]:
    """XML for one element, and the image key it embeds (if any)."""
    k = el["kind"]
    name = f'{k} {sid}'
    if k == "image":
        return (f'<p:pic><p:nvPicPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvPicPr>'
                f'<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
                f'<p:blipFill><a:blip r:embed="@{el.get("image", "logo")}"/><a:stretch>'
                f'<a:fillRect/></a:stretch></p:blipFill>{_sppr(el)}</p:pic>'), el.get("image", "logo")
    if k == "line":
        e = dict(el, fill=None)
        return (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvCxnSpPr/>'
                f'<p:nvPr/></p:nvCxnSpPr>{_sppr(e, "line")}</p:cxnSp>'), None
    if k in ("rect", "roundRect"):
        geom = "roundRect" if k == "roundRect" else "rect"
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr/><p:nvPr/>'
                f'</p:nvSpPr>{_sppr(el, geom)}<p:txBody><a:bodyPr/><a:lstStyle/><a:p>'
                f'<a:endParaRPr lang="ja-JP"/></a:p></p:txBody></p:sp>'), None
    if k in ("title", "body", "sldNum"):
        if k == "title":
            ph = '<p:ph type="title"/>'
        elif k == "sldNum":
            ph = '<p:ph type="sldNum" sz="quarter" idx="12"/>'
        else:
            ph_idx["n"] += 1
            ph = f'<p:ph type="body" sz="quarter" idx="{ph_idx["n"]}"/>'
        if k == "sldNum":
            para = ('<a:p><a:pPr algn="{a}"/><a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" '
                    'type="slidenum">{r}<a:t>‹#›</a:t></a:fld></a:p>').format(
                        a=el.get("align", "r"), r=_rpr(el.get("font", {}), "a:rPr"))
        else:
            para = f'<a:p><a:endParaRPr lang="ja-JP"/></a:p>'
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr>'
                f'<a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr>'
                f'{_sppr(el)}<p:txBody>{_body_pr(el)}<a:lstStyle>{_ppr(el, level=True)}'
                f'</a:lstStyle>{para}</p:txBody></p:sp>'), None
    # plain text box
    runs = "".join(
        f'<a:p>{_ppr(el, level=False)}<a:r>{_rpr(el.get("font", {}), "a:rPr")}'
        f'<a:t>{escape(line)}</a:t></a:r></a:p>'
        for line in (el.get("text") or "").split("\n")) or '<a:p><a:endParaRPr lang="ja-JP"/></a:p>'
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/>'
            f'</p:nvSpPr>{_sppr(el)}<p:txBody>{_body_pr(el)}<a:lstStyle/>{runs}</p:txBody></p:sp>'), None


def _tree(elements: list[dict]) -> tuple[str, list[str]]:
    shapes, images, idx = [], [], {"n": 0}
    for i, el in enumerate(elements, start=2):
        xml, img = _shape(el, i, idx)
        shapes.append(xml)
        if img:
            images.append(img)
    head = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/>'
            '<a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
    return f"<p:spTree>{head}{''.join(shapes)}</p:spTree>", images


def _bind_images(xml: str, images: list[str], first_rid: int) -> tuple[str, dict]:
    rids = {}
    for key in dict.fromkeys(images):
        rids[key] = f"rId{first_rid + len(rids)}"
        xml = xml.replace(f'r:embed="@{key}"', f'r:embed="{rids[key]}"')
    return xml, rids


def _theme(recipe: dict) -> str:
    c = recipe["theme"]["colors"]
    f = recipe["theme"]["fonts"]
    clr = "".join(
        f'<a:{k}><a:srgbClr val="{(c.get(k) or "#000000").lstrip("#")}"/></a:{k}>'
        for k in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4",
                  "accent5", "accent6", "hlink", "folHlink"))
    font = lambda face: (f'<a:latin typeface="{face}"/><a:ea typeface="{face}"/>'
                         f'<a:cs typeface="{face}"/>')
    fill3 = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3
    line3 = ('<a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' * 3)
    eff3 = '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            f'name="{escape(recipe["displayName"])}"><a:themeElements>'
            f'<a:clrScheme name="{escape(recipe["displayName"])}">{clr}</a:clrScheme>'
            f'<a:fontScheme name="{escape(recipe["displayName"])}"><a:majorFont>{font(f["major"])}'
            f'</a:majorFont><a:minorFont>{font(f["minor"])}</a:minorFont></a:fontScheme>'
            f'<a:fmtScheme name="{escape(recipe["displayName"])}"><a:fillStyleLst>{fill3}'
            f'</a:fillStyleLst><a:lnStyleLst>{line3}</a:lnStyleLst><a:effectStyleLst>{eff3}'
            f'</a:effectStyleLst><a:bgFillStyleLst>{fill3}</a:bgFillStyleLst></a:fmtScheme>'
            f'</a:themeElements></a:theme>')


def _text_styles(recipe: dict) -> str:
    els = recipe["master"]["elements"]
    title = next((e for e in els if e["kind"] == "title"), {})
    body = next((e for e in els if e["kind"] == "body"), {})
    t = _ppr(title, level=True)
    b = _ppr(body, level=True)
    return (f'<p:txStyles><p:titleStyle>{t}</p:titleStyle><p:bodyStyle>{b}</p:bodyStyle>'
            f'<p:otherStyle><a:lvl1pPr>{_rpr(body.get("font", {}))}</a:lvl1pPr></p:otherStyle>'
            f'</p:txStyles>')


def build(recipe: dict, out: Path) -> Path:
    files: dict[str, bytes | str] = {}
    media: dict[str, str] = {}                 # image key -> ppt/media/<file>
    for key, path in (recipe.get("images") or {}).items():
        src = ROOT / path
        if not src.exists():
            raise SystemExit(f"image '{key}' not found: {path}")
        media[key] = f"image-{key}{src.suffix.lower()}"
        files[f"ppt/media/{media[key]}"] = src.read_bytes()

    def rels(entries: list[tuple[str, str, str]]) -> str:
        body = "".join(f'<Relationship Id="{i}" Type="{REL}/{t}" Target="{tg}"/>'
                       for i, t, tg in entries)
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
                f'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{body}</Relationships>')

    layouts = recipe["layouts"]
    # master
    mtree, mimgs = _tree(recipe["master"]["elements"])
    n = len(layouts)
    mxml, mrids = _bind_images(mtree, mimgs, n + 2)
    lid = "".join(f'<p:sldLayoutId id="{2147483649 + i}" r:id="rId{i + 1}"/>' for i in range(n))
    files["ppt/slideMasters/slideMaster1.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldMaster {NS}><p:cSld>'
        f'<p:bg><p:bgPr>{_srgb(recipe["master"].get("background", "#FFFFFF"))}<a:effectLst/>'
        f'</p:bgPr></p:bg>{mxml}</p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" '
        f'accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" '
        f'accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        f'<p:sldLayoutIdLst>{lid}</p:sldLayoutIdLst>{_text_styles(recipe)}</p:sldMaster>')
    files["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = rels(
        [(f"rId{i + 1}", "slideLayout", f"../slideLayouts/slideLayout{i + 1}.xml") for i in range(n)]
        + [(f"rId{n + 1}", "theme", "../theme/theme1.xml")]
        + [(rid, "image", f"../media/{media[k]}") for k, rid in mrids.items()])
    # layouts
    for i, lay in enumerate(layouts, start=1):
        tree, imgs = _tree(lay["elements"])
        xml, rids = _bind_images(tree, imgs, 2)
        show = "1" if lay.get("showMaster", True) else "0"
        files[f"ppt/slideLayouts/slideLayout{i}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldLayout {NS} '
            f'showMasterSp="{show}" preserve="1" userDrawn="1"><p:cSld name="{escape(lay["name"])}">'
            f'{xml}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')
        files[f"ppt/slideLayouts/_rels/slideLayout{i}.xml.rels"] = rels(
            [("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]
            + [(rid, "image", f"../media/{media[k]}") for k, rid in rids.items()])
    files["ppt/theme/theme1.xml"] = _theme(recipe)
    w, h = _emu(recipe["page"]["w"]), _emu(recipe["page"]["h"])
    files["ppt/presentation.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentation {NS} '
        f'saveSubsetFonts="1"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
        f'</p:sldMasterIdLst><p:sldSz cx="{w}" cy="{h}"/><p:notesSz cx="{h}" cy="{w}"/>'
        f'</p:presentation>')
    files["ppt/_rels/presentation.xml.rels"] = rels([
        ("rId1", "slideMaster", "slideMasters/slideMaster1.xml"),
        ("rId2", "theme", "theme/theme1.xml"),
        ("rId3", "presProps", "presProps.xml"),
        ("rId4", "viewProps", "viewProps.xml"),
        ("rId5", "tableStyles", "tableStyles.xml")])
    files["ppt/presProps.xml"] = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                  f'<p:presentationPr {NS}/>')
    files["ppt/viewProps.xml"] = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                  f'<p:viewPr {NS}/>')
    files["ppt/tableStyles.xml"] = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                    '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/'
                                    'drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>')
    files["_rels/.rels"] = rels([("rId1", "officeDocument", "ppt/presentation.xml")])
    ct = "application/vnd.openxmlformats-officedocument.presentationml"
    overrides = [("/ppt/presentation.xml", f"{ct}.presentation.main+xml"),
                 ("/ppt/slideMasters/slideMaster1.xml", f"{ct}.slideMaster+xml"),
                 ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
                 ("/ppt/presProps.xml", f"{ct}.presProps+xml"),
                 ("/ppt/viewProps.xml", f"{ct}.viewProps+xml"),
                 ("/ppt/tableStyles.xml", f"{ct}.tableStyles+xml")]
    overrides += [(f"/ppt/slideLayouts/slideLayout{i}.xml", f"{ct}.slideLayout+xml")
                  for i in range(1, n + 1)]
    files["[Content_Types].xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.'
        'openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType='
        '"application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" '
        'ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
        '<Default Extension="jpeg" ContentType="image/jpeg"/>'
        + "".join(f'<Override PartName="{p}" ContentType="{c}"/>' for p, c in overrides)
        + "</Types>")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", files.pop("[Content_Types].xml"))
        for path, data in files.items():
            z.writestr(path, data)
    return out


def upload(path: Path, title: str, folder: str | None) -> str:
    """Upload the .pptx converted to Google Slides; returns the new presentation ID."""
    import _auth
    from googleapiclient.http import MediaIoBaseUpload
    _, drive = _auth.services()
    meta = {"name": title, "mimeType": "application/vnd.google-apps.presentation"}
    if folder:
        meta["parents"] = [re.sub(r".*/folders/([^/?]+).*", r"\1", folder)]
    media = MediaIoBaseUpload(io.BytesIO(path.read_bytes()), resumable=False, mimetype=(
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"))
    f = drive.files().create(body=meta, media_body=media, fields="id",
                             supportsAllDrives=True).execute()
    return f["id"]


# Keys a re-read of the master replaces. Everything else in a template --
# roles, notes, colours, page-number style, design system, format -- was set
# by hand and survives a rebuild.
INSPECTED_KEYS = ("sourceUrl", "presentationId", "pageSize", "existingSlideIds",
                  "masters", "masterDecorations", "layouts")
# What inspect_template writes on each layout; anything else was set by hand
LAYOUT_INSPECTED = ("layoutId", "displayName", "masterObjectId", "placeholders",
                    "hasPageNumber", "elements", "textStyles", "decorations")


def register(deck: str, templates: list[str]) -> list[str]:
    """Re-read a built master and point each template at it.

    The rebuilt deck has new presentation, master and layout IDs, and its
    layouts are keyed by name (L_01, L_20 ...) the same way every build, so
    the hand-set roles keep naming the right layouts. A role whose layout is
    gone is reported, never silently dropped.
    """
    import subprocess
    import tempfile
    pid = re.sub(r".*/d/([^/]+).*", r"\1", deck)
    with tempfile.TemporaryDirectory() as tmp:
        emitted = Path(tmp) / "inspected.json"
        subprocess.run([sys.executable, str(ROOT / "scripts" / "inspect_template.py"), pid,
                        "--emit", str(emitted), "--name", "recipe-register"],
                       check=True, cwd=ROOT, stdout=subprocess.DEVNULL)
        fresh = json.loads(emitted.read_text(encoding="utf-8"))
    problems = []
    for path in templates:
        p = Path(path)
        tpl = json.loads(p.read_text(encoding="utf-8"))
        old_layouts = tpl.get("layouts") or {}
        for key in INSPECTED_KEYS:
            if key in fresh:
                tpl[key] = fresh[key]
        # Keys a person set on a layout (subtitleSlot ...) are not in what
        # inspect_template reads; carry them to the layout of the same key
        for lk, layout in (tpl.get("layouts") or {}).items():
            for k, v in (old_layouts.get(lk) or {}).items():
                if k not in layout and k not in LAYOUT_INSPECTED:
                    layout[k] = v
        for role, layout in (tpl.get("roles") or {}).items():
            if layout not in tpl["layouts"]:
                problems.append(f"{p.name}: role {role} names layout {layout}, "
                                f"which the new master does not have")
        p.write_text(json.dumps(tpl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"registered: {p} -> {pid}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract", help="read a deck's master and layouts into a recipe")
    e.add_argument("deck")
    e.add_argument("--name", required=True)
    e.add_argument("--display")
    e.add_argument("--logo", help="repository path of the image the master's pictures use")
    e.add_argument("--out")
    b = sub.add_parser("build", help="write the .pptx (and optionally upload it)")
    b.add_argument("--recipe", required=True)
    b.add_argument("--out")
    b.add_argument("--upload", action="store_true")
    b.add_argument("--folder")
    b.add_argument("--register", action="append", default=[], metavar="TEMPLATE",
                   help="after --upload, point this templates/<id>.json at the new master")
    g = sub.add_parser("register", help="point templates at a built master")
    g.add_argument("deck")
    g.add_argument("--template", action="append", required=True)
    a = ap.parse_args()
    if a.cmd == "register":
        problems = register(a.deck, a.template)
        for msg in problems:
            print(f"  ! {msg}", file=sys.stderr)
        return 1 if problems else 0
    if a.cmd == "extract":
        recipe = extract(a.deck, name=a.name, display=a.display, logo=a.logo)
        out = Path(a.out) if a.out else RECIPES / f"{a.name}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"recipe: {out} ({len(recipe['layouts'])} layouts)")
        return 0
    recipe = json.loads(Path(a.recipe).read_text(encoding="utf-8"))
    out = Path(a.out) if a.out else ROOT / "out" / "masters" / f"{recipe['name']}.pptx"
    build(recipe, out)
    print(f"pptx: {out}")
    if a.upload:
        pid = upload(out, recipe["displayName"], a.folder)
        print(f"master: https://docs.google.com/presentation/d/{pid}/edit")
        if a.register:
            problems = register(pid, a.register)
            for msg in problems:
                print(f"  ! {msg}", file=sys.stderr)
            return 1 if problems else 0
    elif a.register:
        print("--register needs --upload", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
