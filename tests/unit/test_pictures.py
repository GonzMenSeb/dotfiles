import unittest

from tests.vm.pictures import channels, close_to, css_alpha, css_shadow, runs


class Row:
    def __init__(self, text):
        self.text = text

    def pixel(self, x, y):
        return "#ffffff" if self.text[x] == "x" else "#000000"


LIT = lambda colour: colour == "#ffffff"


class Runs(unittest.TestCase):
    def scan(self, text):
        return runs(Row(text), [(x, 0) for x in range(len(text))], LIT)

    def test_runs_are_indices_into_the_points(self):
        self.assertEqual(self.scan("..xx...x.xxx"), [(2, 2), (7, 1), (9, 3)])

    def test_a_run_reaching_the_end_is_kept(self):
        self.assertEqual(self.scan("..xx"), [(2, 2)])

    def test_nothing_lit(self):
        self.assertEqual(self.scan("...."), [])

    def test_points_may_run_down_a_column(self):
        self.assertEqual(runs(Row("x.x"), [(2, 5), (1, 9), (0, 3)], LIT), [(0, 1), (2, 1)])


class Colours(unittest.TestCase):
    def test_channels_and_tolerance(self):
        self.assertEqual(channels("#0a141e"), [10, 20, 30])
        self.assertTrue(close_to("#0a141e", "#0b131f", 1))
        self.assertFalse(close_to("#0a141e", "#0d141e", 2))

    def test_css_shadow_is_parsed_and_centred_by_the_blur(self):
        shadow = css_shadow("0px 8px 24px 2px rgba(0,0,0,0.5)")
        self.assertEqual(shadow, {"y": 8, "blur": 24, "spread": 2, "alpha": 0.5})
        inside = css_alpha(shadow, (200, 100), (100, 58))
        self.assertAlmostEqual(inside, 0.5, places=3)
        self.assertLess(css_alpha(shadow, (200, 100), (-30, 58)), 0.01)


if __name__ == "__main__":
    unittest.main()
