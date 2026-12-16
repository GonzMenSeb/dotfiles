import json
import unittest

from generate.chart import load_surface
from tests.unit.helpers import REPO

NV = load_surface("nv")
REVIEW = load_surface("nv-review")
CHART = (REPO / "chart" / "terminal.html").read_text().splitlines()


class NeovimSpecGaps(unittest.TestCase):
    def test_screen_rows(self):
        self.assertEqual(NV["nv.screen.rows"], 40)
        self.assertEqual(NV["nv.screen.rows"], NV["nv.terminal.rows"] + 2)

    def test_virtual_text_shape(self):
        self.assertEqual(NV["nv.diagnostic.virtual-text.prefix"], "●")
        self.assertEqual(NV["nv.diagnostic.virtual-text.gap"], 2)

    def test_fold_text_examples(self):
        self.assertEqual(REVIEW["nv-review.diff.fold.text.long"], "+--- 17 lines: package proxy")
        self.assertEqual(REVIEW["nv-review.diff.fold.text.short"],
                         "+---  6 lines: // Len reports how many upstreams the pool holds.")

    def test_conflict_recorded(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        conflict = conflicts["go field names in the hero"]
        self.assertEqual(len(conflict["sides"]), 2)
        for side in conflict["sides"]:
            self.assertIn(side["snippet"], CHART[side["line"] - 1])
        self.assertIn("ruling", conflict)


if __name__ == "__main__":
    unittest.main()
