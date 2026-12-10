"""Templates keep their look unless a change means to alter it.

Each (spec, template) pair in render_snapshot.CASES is built offline and the
exact API requests are hashed. A mismatch means the requests changed: if the
change is intended (a template now bound to a design system, say), look at
the difference with `render_snapshot.py --spec … --template … --out` before
and after, then run `render_snapshot.py --update`.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import render_snapshot as rs  # noqa: E402


class RenderSnapshotTest(unittest.TestCase):
    def test_requests_match_the_recorded_hashes(self):
        golden = json.loads(Path(rs.GOLDEN).read_text())
        changed = []
        for spec, template in rs.CASES:
            k = rs.key(spec, template)
            got = rs.digest(rs.render(spec, template))
            if golden.get(k) != got:
                changed.append(k)
        self.assertEqual(changed, [], "requests changed for: " + ", ".join(changed))


if __name__ == "__main__":
    unittest.main()
