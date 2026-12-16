import re
import unittest

from generate.shellchart import NERD
from tests.vm import test_shell as cells

CHART = cells.CHART


def chart_rows():
    for case in CHART["anatomy"] + CHART["session"]:
        yield case["left"]
        yield case["right"]
    yield from CHART["newtab"]["rows"]
    yield from CHART["text"]
    yield from CHART["compact"]


class ChartRows(unittest.TestCase):
    def test_every_placeholder_expands_to_one_character(self):
        for row in chart_rows():
            for char, *_ in cells.want(row):
                self.assertEqual(len(char), 1, char)
                self.assertFalse(char.startswith("{"), char)

    def test_icons_and_marks_expand_to_the_generators_glyphs(self):
        self.assertEqual(cells.glyph("{icon:branch}"), NERD["branch"])
        self.assertEqual(cells.glyph("{dot}"), "•")
        self.assertEqual(cells.glyph("x"), "x")

    def test_a_prompt_row_with_a_right_side_is_exactly_the_terminal_wide(self):
        for case in CHART["anatomy"] + CHART["session"]:
            row = cells.chart_row(case["left"], case["right"], case["cols"])
            if case["right"]:
                self.assertEqual(len(row), case["cols"])
                self.assertEqual(row[-1], case["right"][-1])
            else:
                self.assertEqual(row, case["left"])

    def test_the_panels_framed_rows_agree_on_where_key_and_value_start(self):
        framed = [cells.want(row) for row in CHART["newtab"]["rows"] if cells.opens_with(row, "│")]
        self.assertEqual(len({cells.key_and_value_columns(row) for row in framed}), 1)
        self.assertEqual({row[cells.WIDTH - 1][0] for row in framed}, {"│"})
        self.assertEqual({len(row) for row in framed}, {cells.WIDTH})


class Comparison(unittest.TestCase):
    def cell(self, char, fg="#ffffff", bg=None):
        return (char, fg, bg)

    def test_the_foreground_of_a_space_is_not_compared_but_its_background_is(self):
        self.assertEqual(cells.differences([self.cell(" ", "#111111")], [self.cell(" ", "#222222")]), [])
        self.assertEqual(len(cells.differences([self.cell(" ", bg="#111111")], [self.cell(" ")])), 1)

    def test_character_and_foreground_of_a_glyph_are_compared(self):
        self.assertEqual(len(cells.differences([self.cell("a")], [self.cell("b")])), 1)
        self.assertEqual(len(cells.differences([self.cell("a", "#111111")], [self.cell("a", "#222222")])), 1)
        self.assertEqual(cells.differences([self.cell("a")], [self.cell("a")]), [])

    def test_the_prompt_regex_counts_every_arrow(self):
        self.assertTrue(re.search(cells.prompts(2), "a ❯\nb\n❯ c"))
        self.assertFalse(re.search(cells.prompts(2), "a ❯\nb"))


if __name__ == "__main__":
    unittest.main()
