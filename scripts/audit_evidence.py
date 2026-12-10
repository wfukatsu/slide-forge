#!/usr/bin/env python3
"""Run the evidence and storyline audits on a spec, without a template.

    .venv/bin/python scripts/audit_evidence.py --spec deck.json
    .venv/bin/python scripts/audit_evidence.py --spec out/<deck>/evidence.json --strict

``build_deck.py --dry-run`` already runs these audits on a deck spec. This
entry point is for what build_deck never sees: a deck drawn by code (the
Scalar proposal builder, a deck module) keeps an *outline ledger* next to
it, a JSON file with ``"outline": true``, the ``sources``, ``dataPoints``,
``storyline`` and ``decisionAudit`` blocks, and ``slides`` listing each page
as ``{"id", "title", "shows": [data point ids]}``. The same file then feeds
``build_sources.py`` for the source workbook (``references/evidence.md``).

Exit status: 1 on a structural problem, or on a blocking finding with
``--strict``; advice never fails.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _i18n import t, register  # noqa: E402
import evidence  # noqa: E402
import storyline_audit  # noqa: E402

register({
    "Run the evidence and storyline audits on a spec or an outline ledger":
        "spec かアウトライン台帳に、出典・ストーリーの検査をかける",
    "path to the spec or outline ledger JSON":
        "spec かアウトライン台帳の JSON のパス",
    "fail on blocking findings": "ブロックする指摘があれば失敗にする",
    "The spec has problems:": "spec に問題があります:",
    "Advice ({n}; does not fail):": "助言（{n} 件。失敗にはしません）:",
    "Blocking findings ({n}; fail --strict):":
        "ブロックする指摘（{n} 件。--strict では失敗）:",
    "The spec has none of sources, dataPoints, storyline or decisionAudit; "
    "nothing to audit":
        "spec に sources・dataPoints・storyline・decisionAudit のどれもない"
        "ので、検査するものがありません",
    "evidence and storyline audit: no problems":
        "出典・ストーリーの検査: 問題なし",
})


def main() -> int:
    ap = argparse.ArgumentParser(description=t(
        "Run the evidence and storyline audits on a spec or an outline ledger"))
    ap.add_argument("--spec", required=True,
                    help=t("path to the spec or outline ledger JSON"))
    ap.add_argument("--strict", action="store_true",
                    help=t("fail on blocking findings"))
    args = ap.parse_args()
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    if not (evidence.enabled(spec) or "storyline" in spec
            or "decisionAudit" in spec):
        print(t("The spec has none of sources, dataPoints, storyline or "
                "decisionAudit; nothing to audit"))
        return 0
    problems = evidence.check_spec(spec) + storyline_audit.check_spec(spec)
    if problems:
        print(t("The spec has problems:"), file=sys.stderr)
        for msg in problems:
            print(f"  - {msg}", file=sys.stderr)
        return 1
    blocking: list[str] = []
    advice: list[str] = []
    for module in (evidence, storyline_audit):
        b, a = module.audit_split(spec)
        blocking += b
        advice += a
    if advice:
        print(t("Advice ({n}; does not fail):", n=len(advice)))
        for msg in advice:
            print(f"  - {msg}")
    if blocking:
        print(t("Blocking findings ({n}; fail --strict):", n=len(blocking)),
              file=sys.stderr)
        for msg in blocking:
            print(f"  - {msg}", file=sys.stderr)
        return 1 if args.strict else 0
    print(t("evidence and storyline audit: no problems"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
