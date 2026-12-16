import json
import shutil
import unittest

from generate.claudechart import OUT, chart_data, strip_rows
from tests.render import ansicells

STRIPS = "mid narrow tiny fresh ctx-warm ctx-near limit-close cache-cooling cache-cold worktree beat-0 beat-1 beat-2 beat-3".split()


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(OUT.read_text())

    def test_27_tokens_resolve_the_charts_palette(self):
        tokens = self.data["theme_tokens"]
        self.assertEqual(len(tokens), 27)
        self.assertEqual((tokens["claude"], tokens["selectionBg"], tokens["rate_limit_fill"]), ("#d42a35", "#3d0c12", "#6e0f17"))
        self.assertEqual((tokens["diffAdded"], tokens["bashBorder"]), ("#20241d", "#c9a46b"))

    def test_verbs_and_tip(self):
        self.assertEqual(len(self.data["spinner_verbs"]), 15)
        self.assertEqual(self.data["spinner_verbs"][0], "Clotting")
        self.assertTrue(self.data["hero_tip"].startswith("The ctx percentage"))

    def test_14_strips_have_two_rows_at_the_widths_of_their_terminal(self):
        strips = self.data["strips"]
        self.assertEqual(sorted(strips), sorted(STRIPS))
        widths = {"narrow": 88, "tiny": 60}
        for name, rows in strips.items():
            self.assertEqual(len(rows), 2, name)
            self.assertEqual(len(rows[0]), widths.get(name, 120), name)
        self.assertEqual(len(strips["fresh"][1]), 26)
        self.assertLess(len(strips["fresh"][1]), len(strips["mid"][1]))

    def test_glyphs_are_the_scripts_characters(self):
        first = "".join(char for char, _, _ in self.data["strips"]["worktree"][0])
        self.assertTrue(first.startswith(" "))
        self.assertIn("", first)
        self.assertIn("⇡", "".join(char for char, _, _ in self.data["strips"]["mid"][0]))
        self.assertIn("○", "".join(char for char, _, _ in self.data["strips"]["cache-cold"][1]))


class Helpers(unittest.TestCase):
    def test_strip_rows_turn_glyphs_into_characters_and_font_weight_into_bold(self):
        html = ('<div class="cc-r"><span style="color:#B46B9E"><i class="cc-g cc-g-dir"></i></span> '
                '<span style="color:#d08cbc;font-weight:600">a&amp;b</span><span class="cc-fill" style="color:#6e0f17">'
                '<i class="cc-g cc-g-on"></i></span></div><div class="cc-r">x</div>')
        self.assertEqual(strip_rows(html), [
            [["", "#b46b9e", False], [" ", None, False], ["a", "#d08cbc", True], ["&", "#d08cbc", True],
             ["b", "#d08cbc", True], ["━", "#6e0f17", False]],
            [["x", None, False]],
        ])

    def test_ansi_parser_handles_truecolor_and_bold(self):
        rows = ansicells.parse("\x1b[38;2;1;2;3m\x1b[1mab\x1b[0m c\x1b[22m\n\x1b[38;2;255;0;16mz\x1b[39mq\x1b[0m\n")
        self.assertEqual(rows[0], [("a", "#010203", True), ("b", "#010203", True), (" ", None, False), ("c", None, False)])
        self.assertEqual(rows[1], [("z", "#ff0010", False), ("q", None, False)])

    def test_ansi_parser_refuses_codes_it_does_not_know(self):
        with self.assertRaises(ValueError):
            ansicells.parse("\x1b[4mx")


@unittest.skipUnless(shutil.which("node"), "node is a generator dependency only")
class Generator(unittest.TestCase):
    def test_committed_fixture_matches_the_generator(self):
        self.assertEqual(chart_data(), json.loads(OUT.read_text()))


if __name__ == "__main__":
    unittest.main()
