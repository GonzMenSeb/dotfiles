import unittest

from tests.render.nvimui import Cell, Grid, Run

CRYPT, BONE = 0x121014, 0xd9cfcf


def batch(*events):
    return [[name, *calls] for name, *calls in events]


class GridEvents(unittest.TestCase):
    def grid(self, rows=2, cols=6):
        grid = Grid()
        grid.apply(batch(("default_colors_set", [BONE, CRYPT, 0xff0000, -1, -1]), ("grid_resize", [1, cols, rows])))
        return grid

    def test_hl_attr_define_and_grid_line_make_cells(self):
        grid = self.grid()
        grid.apply(batch(
            ("hl_attr_define", [1, {"foreground": BONE, "background": CRYPT, "bold": True}, {}, []]),
            ("grid_line", [1, 0, 0, [["h", 1], ["i", 1]], False]),
        ))
        self.assertEqual(grid.cell(0, 0), Cell("h", "#d9cfcf", "#121014", None, True, False, False, False, False))
        self.assertEqual(grid.text(0)[:2], "hi")

    def test_repeat_and_missing_hl_id_carry_forward(self):
        grid = self.grid()
        grid.apply(batch(
            ("hl_attr_define", [1, {"foreground": 0xaa0000}, {}, []]),
            ("hl_attr_define", [2, {"italic": True}, {}, []]),
            ("grid_line", [1, 0, 0, [["a", 1, 3], ["b"], ["c", 2], ["d"]], False]),
        ))
        self.assertEqual(grid.text(0), "aaabcd")
        self.assertEqual([grid.cell(0, col).fg for col in range(6)], ["#aa0000"] * 4 + ["#d9cfcf"] * 2)
        self.assertEqual([grid.cell(0, col).italic for col in range(6)], [False] * 4 + [True] * 2)

    def test_default_colours_become_none(self):
        grid = Grid()
        grid.apply(batch(("default_colors_set", [-1, -1, -1, -1, -1]), ("grid_resize", [1, 2, 1]),
                         ("grid_line", [1, 0, 0, [["x", 0]], False])))
        self.assertEqual(grid.cell(0, 0), Cell("x", None, None, None, False, False, False, False, False))

    def test_black_default_means_normal_is_unset(self):
        grid = Grid()
        grid.apply(batch(("default_colors_set", [BONE, 0, 0xff0000, 0, 0]), ("grid_resize", [1, 2, 1]),
                         ("grid_line", [1, 0, 0, [["x", 0]], False])))
        self.assertEqual(grid.cell(0, 0), Cell("x", "#d9cfcf", None, None, False, False, False, False, False))

    def test_runs_merge_equal_attributes(self):
        grid = self.grid(1, 5)
        grid.apply(batch(
            ("hl_attr_define", [1, {"foreground": 0x111111, "undercurl": True}, {}, []]),
            ("grid_line", [1, 0, 0, [["a", 1], ["b"], ["c", 0], ["d"], ["e", 1]], False]),
        ))
        plain = ("#d9cfcf", "#121014", False, False, False, False)
        self.assertEqual(grid.runs(0), [
            Run("ab", "#111111", "#121014", False, False, False, True),
            Run("cd", *plain),
            Run("e", "#111111", "#121014", False, False, False, True),
        ])

    def test_scroll_moves_rows_and_clear_empties(self):
        grid = self.grid(3, 2)
        grid.apply(batch(("grid_line", [1, 0, 0, [["a", 0], ["a"]], False]), ("grid_line", [1, 1, 0, [["b", 0], ["b"]], False]),
                         ("grid_line", [1, 2, 0, [["c", 0], ["c"]], False]), ("grid_scroll", [1, 0, 3, 0, 2, 1, 0])))
        self.assertEqual([grid.text(row) for row in range(2)], ["bb", "cc"])
        grid.apply(batch(("grid_scroll", [1, 0, 3, 0, 2, -1, 0])))
        self.assertEqual([grid.text(row) for row in range(1, 3)], ["bb", "cc"])
        grid.apply(batch(("grid_clear", [1])))
        self.assertEqual(grid.text(1), "  ")

    def test_json_round_trip(self):
        grid = self.grid(1, 3)
        grid.apply(batch(
            ("hl_attr_define", [1, {"foreground": 0x123456, "special": 0xabcdef, "undercurl": True, "reverse": True}, {}, []]),
            ("grid_line", [1, 0, 0, [["x", 1], ["y", 0], ["z", 1]], False]),
        ))
        copy = Grid.from_json(grid.to_json())
        self.assertEqual([copy.cell(0, col) for col in range(3)], [grid.cell(0, col) for col in range(3)])
        self.assertEqual(copy.runs(0), grid.runs(0))


if __name__ == "__main__":
    unittest.main()
