import json
import unittest

from generate.chart import load_surface
from tests.unit.helpers import REPO

CHART = (REPO / "chart" / "terminal.html").read_text().splitlines()
TOPICS = ("terminal title source", "prompt dirty mark", "terminal padding", "quick terminal height")


class ShellSpec(unittest.TestCase):
    def test_pressed_ring_is_oxblood(self):
        tokens = json.loads((REPO / "spec" / "tokens.json").read_text())
        self.assertEqual(load_surface("ghostty")["ghostty.chrome.buttons.pressed.background.ox"], tokens["palette"]["ox"])

    def test_maximize_glyph_is_the_charts_rect(self):
        glyph = load_surface("ghostty")["ghostty.chrome.buttons.glyph.maximize"]
        self.assertIn(glyph, CHART[354])

    def test_logo_offsets(self):
        fetch = load_surface("fffetch")
        cell = fetch["fffetch.cell.width"], fetch["fffetch.cell.height"]
        for name, x, y in (("newtab", 16, 100), ("text", 16, 120), ("split", 8, 20)):
            self.assertEqual((fetch[f"fffetch.mark.{name}.position.x_px"], fetch[f"fffetch.mark.{name}.position.y_px"]), (x, y))
            self.assertEqual((x % cell[0], y % cell[1]), (0, 0))

    def test_four_conflicts_are_recorded(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        for topic in TOPICS:
            self.assertGreaterEqual(len(conflicts[topic]["sides"]), 2, topic)
            self.assertTrue(conflicts[topic]["ruling"], topic)
            for side in conflicts[topic]["sides"]:
                self.assertIn(side["snippet"], CHART[side["line"] - 1], f"{topic}: {side['snippet']}")


if __name__ == "__main__":
    unittest.main()
