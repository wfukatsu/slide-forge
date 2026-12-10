#!/usr/bin/env python3
"""Re-open every web source of an evidence deck spec and look for each excerpt.

    .venv/bin/python scripts/verify_sources.py --spec deck.json            # report only
    .venv/bin/python scripts/verify_sources.py --spec deck.json --write    # record the result in the spec

An excerpt is copied from the page when the number is collected; pages
change and memory slips, so before a deck with web sources is delivered
every sourced data point whose source has a URL is checked again: the page
is fetched, its text extracted (HTML, or PDF when PyMuPDF is installed),
and the excerpt searched for with whitespace, commas and full-width digits
normalised. The result goes to the data point's ``verified``::

    "verified": {"status": "found", "at": "2026-12-10", "by": "script"}

``status`` is ``found`` / ``not_found`` / ``unreachable`` / ``unreadable``.
``evidence.py`` turns everything but ``found`` into advice and a footnote on
the slide, and the source workbook grades the number C. For every
``not_found``, open the page yourself: re-quote the passage, correct the
value or replace the source. Where this script cannot reach the network,
open the pages with the agent's own web tool and set ``verified`` by hand
with ``"by": "agent"``.

This is the one evidence step that needs the network, so it is never part
of ``build_deck.py --dry-run``. Requests carry a generic User-Agent and
nothing about the user. File sources (``file``) are not checked: the
author already holds them.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
import evidence  # noqa: E402

USER_AGENT = "Mozilla/5.0 (compatible; slide-forge-verify/1.0)"
TIMEOUT = 20
MAX_BYTES = 30 * 1024 * 1024

register({
    "Re-open the web sources of an evidence deck spec and look for each "
    "excerpt":
        "出典つきデッキ spec の Web 出典を開き直し、各 excerpt を探す",
    "path to the deck spec JSON": "デッキ spec JSON のパス",
    "record the result in each data point's 'verified'":
        "結果を各データポイントの 'verified' に書き込む",
    "The spec has no 'dataPoints'": "spec に 'dataPoints' がありません",
    "No data point has a web source; nothing to re-check":
        "Web の出典を持つデータポイントがないので、再確認するものがありません",
    "  {status:<11} {id} ← {url}": "  {status:<11} {id} ← {url}",
    "{found} found, {other} to look at ({n} checked)":
        "確認 {found} 件、要確認 {other} 件（{n} 件を検査）",
    "Wrote the results into {path}": "結果を {path} に書き込みました",
    "For each not_found: open the page, then re-quote the passage, correct "
    "the value or replace the source":
        "not_found のものはページを開き、引用し直すか、値を直すか、出典を"
        "差し替えてください",
})


def fetch(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
        ctype = resp.headers.get("Content-Type", "")
        return resp.read(MAX_BYTES), ctype


def _pdftotext(body: bytes) -> str | None:
    """PDF text through poppler's pdftotext, when PyMuPDF is not installed."""
    import shutil
    import subprocess
    import tempfile
    exe = shutil.which("pdftotext")
    if not exe:
        return None
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(body)
        f.flush()
        try:
            out = subprocess.run([exe, "-q", f.name, "-"], capture_output=True,
                                 timeout=120, check=True)
        except (subprocess.SubprocessError, OSError):
            return None
    return out.stdout.decode("utf-8", "replace")


def _xlsx_text(body: bytes) -> str | None:
    """One line per row of every sheet, cells separated by spaces.

    White papers publish each figure's numbers as a workbook; quote a row
    the way it reads here (label, then the values in column order).
    """
    import io
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True,
                                    data_only=True)
    except Exception:   # not a workbook, or openpyxl missing
        return None
    lines = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            cells = []
            for v in row:
                if v is None:
                    continue
                if isinstance(v, float) and v.is_integer():
                    v = int(v)
                cells.append(str(v))
            if cells:
                lines.append(" ".join(cells))
    return "\n".join(lines)


def page_text(body: bytes, ctype: str, url: str) -> str | None:
    """Readable text of a fetched page; None when it cannot be read."""
    path = url.lower().split("?")[0]
    if path.endswith(".xlsx") or "spreadsheetml" in ctype.lower():
        return _xlsx_text(body)
    if "pdf" in ctype.lower() or url.lower().split("?")[0].endswith(".pdf") \
            or body[:5] == b"%PDF-":
        try:
            import fitz  # PyMuPDF
        except ImportError:
            return _pdftotext(body)
        with fitz.open(stream=body, filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc)
    m = re.search(r"charset=([\w-]+)", ctype)
    for enc in ([m.group(1)] if m else []) + ["utf-8", "cp932", "latin-1"]:
        try:
            raw = body.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        return None
    raw = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return html.unescape(raw)


def _norm(s: str) -> str:
    s = s.translate(str.maketrans("０１２３４５６７８９．，％（）",
                                  "0123456789.,%()"))
    s = s.replace(" ", " ")
    return re.sub(r"[\s,、，]+", "", s).lower()


def contains(text: str, excerpt: str) -> bool:
    return _norm(excerpt) in _norm(text)


def verify(spec: dict, fetcher=fetch, today: _dt.date | None = None
           ) -> list[tuple[str, str, str]]:
    """Check every web-sourced point; returns (id, url, status) and updates spec."""
    today = today or _dt.date.today()
    srcs = evidence.sources(spec)
    cache: dict[str, tuple[str | None, str]] = {}
    results = []
    claims = [c for c in spec.get("claims") or [] if isinstance(c, dict)]
    for d in (spec.get("dataPoints") or []) + claims:
        if not isinstance(d, dict):
            continue
        if d not in claims and evidence.kind(d) != "sourced":
            continue
        url = d.get("url") or (srcs.get(d.get("sourceId")) or {}).get("url")
        if not url or not d.get("excerpt"):
            continue
        if url not in cache:
            try:
                body, ctype = fetcher(url)
            except (urllib.error.URLError, OSError, ValueError):
                cache[url] = (None, "unreachable")
            else:
                text = page_text(body, ctype, url)
                cache[url] = (text, "ok" if text is not None else "unreadable")
        text, state = cache[url]
        if state != "ok":
            status = state
        else:
            status = "found" if contains(text, str(d["excerpt"])) else "not_found"
        d["verified"] = {"status": status, "at": today.isoformat(),
                         "by": "script"}
        results.append((d["id"], url, status))
    return results


def main() -> int:
    ap = argparse.ArgumentParser(
        description=t("Re-open the web sources of an evidence deck spec and "
                      "look for each excerpt"))
    ap.add_argument("--spec", required=True, help=t("path to the deck spec JSON"))
    ap.add_argument("--write", action="store_true",
                    help=t("record the result in each data point's 'verified'"))
    args = ap.parse_args()
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    if not spec.get("dataPoints"):
        print(t("The spec has no 'dataPoints'"), file=sys.stderr)
        return 1
    results = verify(spec)
    if not results:
        print(t("No data point has a web source; nothing to re-check"))
        return 0
    for dp_id, url, status in results:
        print(t("  {status:<11} {id} ← {url}", status=status, id=dp_id, url=url))
    found = sum(1 for r in results if r[2] == "found")
    print(t("{found} found, {other} to look at ({n} checked)", found=found,
            other=len(results) - found, n=len(results)))
    if args.write:
        with open(args.spec, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(t("Wrote the results into {path}", path=args.spec))
    if found < len(results):
        print(t("For each not_found: open the page, then re-quote the "
                "passage, correct the value or replace the source"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
