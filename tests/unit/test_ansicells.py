import unittest

from tests.render import ansicells

RED = "\x1b[38;2;212;42;53m"
BOLD = "\x1b[1m"
RESET = "\x1b[0m"


class Differences(unittest.TestCase):
    def test_equal_rows_have_none(self):
        expected = [[["a", "#d42a35", False], [" ", None, False], ["b", "#d42a35", True]]]
        text = f"{RED}a {BOLD}b{RESET}\n"
        self.assertEqual(ansicells.differences(expected, text), [])

    def test_a_wrong_colour_or_weight_names_its_cell(self):
        expected = [[["a", "#d42a35", False], ["b", "#d42a35", True]]]
        text = f"{RED}ab{RESET}\n"
        self.assertEqual(len(ansicells.differences(expected, text)), 1)
        self.assertIn("column 1", ansicells.differences(expected, text)[0])

    def test_blank_cells_ignore_colour(self):
        expected = [[[" ", "#d42a35", False]]]
        self.assertEqual(ansicells.differences(expected, " \n"), [])

    def test_row_and_cell_counts_are_compared(self):
        expected = [[["a", None, False]], [["b", None, False]]]
        self.assertEqual(len(ansicells.differences(expected, "a\n")), 1)
        self.assertEqual(len(ansicells.differences(expected[:1], "ab\n")), 1)


if __name__ == "__main__":
    unittest.main()
