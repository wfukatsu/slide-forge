#!/usr/bin/env python3
"""Record the exact Slides API requests a spec would send, offline.

A design change that should leave a template's look alone can only be shown
to do so by comparing what is sent: thumbnails differ by a pixel, request
JSON does not. This builds a spec against a template with no API (a deck
object with no services), the way `build_deck.py` would, and returns the
batch requests.

    .venv/bin/python scripts/render_snapshot.py --spec examples/charts-demo.json \\
        --template templates/blank-16x9.json --out out/snap.json

tests/test_render_snapshot.py keeps a hash per (spec, template) pair in
tests/golden/render-hashes.json; `--update` rewrites those hashes after an
intended change. Pictures are not uploaded: they get a fake offline:// URL,
and any other API call raises.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_deck as bd  # noqa: E402
import diagrams  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _OfflineAssets:
    """Stands in for images.AssetStore: no upload, a stable fake URL.

    The real store uploads local pictures (a pie chart is one) to Drive the
    moment a figure is drawn. A snapshot must never touch the network.
    """
    temp_ids: list = []
    shared_ids: list = []

    def url_for(self, source: str) -> str:
        return "offline://" + os.path.basename(str(source))

    def defer(self, source: str, props: dict) -> None:
        props["url"] = self.url_for(source)

    def flush(self) -> int:
        return 0

    def cleanup(self) -> None:
        pass


def _no_network(*_a, **_k):
    raise RuntimeError("render_snapshot is offline: a figure asked for the API")
GOLDEN = os.path.join(ROOT, "tests", "golden", "render-hashes.json")

# (spec, template) pairs that stand for the looks in use: the blank and
# consulting create-mode templates, and the corporate masters (copy mode)
CASES = [
    ("examples/charts-demo.json", "templates/blank-16x9.json"),
    ("examples/cloud-architecture.json", "templates/blank-16x9.json"),
    ("examples/event-announcement.json", "templates/blank-16x9.json"),
    ("examples/code-blocks-demo.json", "templates/blank-16x9.json"),
    ("examples/evidence-manufacturing-demo.json", "templates/blank-16x9.json"),
    ("examples/read-alone-guide.json", "templates/blank-16x9.json"),
    ("examples/evidence-demo.json", "templates/blank-16x9.json"),
    ("examples/consulting-format-demo.json", "templates/consulting-16x9.json"),
    ("examples/charts-demo.json", "templates/consulting-16x9.json"),
    ("examples/charts-demo.json", "templates/scalar-2026.json"),
    ("examples/read-alone-guide.json", "templates/scalar-2026.json"),
    ("examples/charts-demo.json", "templates/corporate.json"),
    ("examples/charts-demo.json", "templates/scalar-fy27.json"),
]


def render(spec_path: str, template_path: str) -> list[dict]:
    """The batch requests for one spec on one template, deterministic."""
    template = bd.load_template(os.path.join(ROOT, template_path))
    with open(os.path.join(ROOT, spec_path), encoding="utf-8") as f:
        spec = json.load(f)
    spec = copy.deepcopy(spec)
    bd.expand_slide_templates(spec)
    bd.apply_spec_defaults(spec, template)
    bd.resolve_image_slots(template, spec)
    import evidence
    spec = evidence.substitute(spec)
    # Object ids count up per process; start every render from zero
    diagrams.Canvas._seq = 0
    # Ids carry a per-process random token; fix it so two runs compare
    diagrams._RUN_TOKEN = "snap"
    bd._RUN_TOKEN = "snap"
    import _auth
    _auth.services = _no_network        # fail loudly rather than upload
    _auth.sheets_service = _no_network
    deck = bd.TemplateDeck(None, None, "SNAPSHOT", template)
    deck.assets = _OfflineAssets()
    deck.lang = spec.get("lang")
    deck.spreadsheet = spec.get("spreadsheet")
    bd.build_from_spec(deck, spec)
    deck.add_page_numbers()
    return deck.requests


def digest(requests: list[dict]) -> str:
    blob = json.dumps(requests, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def key(spec_path: str, template_path: str) -> str:
    return f"{spec_path} @ {template_path}"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--spec")
    p.add_argument("--template")
    p.add_argument("--out", help="write the requests here (JSON)")
    p.add_argument("--update", action="store_true",
                   help="rewrite tests/golden/render-hashes.json for CASES")
    args = p.parse_args()
    if args.update:
        hashes = {key(s, t): digest(render(s, t)) for s, t in CASES}
        os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
        with open(GOLDEN, "w", encoding="utf-8") as f:
            json.dump(hashes, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"{len(hashes)} hashes -> {os.path.relpath(GOLDEN, ROOT)}")
        return 0
    if not (args.spec and args.template):
        p.error("--spec and --template (or --update)")
    reqs = render(args.spec, args.template)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(reqs, f, indent=1, ensure_ascii=False, sort_keys=True)
    print(f"{len(reqs)} requests, sha256 {digest(reqs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
