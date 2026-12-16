import unittest

from generate import monitors
from generate.chart import load_surface
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.terminal import capture, file_hash, grids, section

BTOP = load_surface("btop")
COLS, ROWS = BTOP["btop.screen.cols"], BTOP["btop.screen.rows"]
CONF = "~/.config/btop/btop.conf"
BRAILLE = range(0x2800, 0x2900)
SMALL = (80, 24)
FIRST, SECOND, QUIT = 4.0, 6.0, 6.5
DOWN = (4.5, r"\e[B")


def gradient(name):
    return monitors.btop_gradient([BTOP[f"btop.gradient.{name}.stop{n}"] for n in range(3)])


def setUpModule():
    first_install()


class Btop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hash_before = file_hash(CONF)
        cls.result = capture(["btop"], COLS, ROWS, snapshots=[FIRST, SECOND], sends=[DOWN, (QUIT, "q")], timeout=12)
        cls.hash_after = file_hash(CONF)
        cls.first, cls.second = grids(cls.result)

    def cells(self, grid, rows, predicate):
        return [(row, column, cell) for row in rows for column, cell in enumerate(grid.cells[row]) if predicate(cell)]

    def title_row(self, hotkey):
        row = self.first.find(hotkey)
        self.assertIsNotNone(row, hotkey)
        return row[0]

    def test_no_cell_has_a_background_before_selection(self):
        backgrounds = {cell.bg for row in self.first.cells for cell in row}
        self.assertEqual(backgrounds, {"default"})

    def test_boxes_titles_and_hotkeys(self):
        box = BTOP["btop.theme.cpu_box"]
        self.assertEqual(self.first.cell(0, 0).ch, "╭")
        self.assertEqual(self.first.cell(0, 0).fg, box)
        for _, _, cell in self.cells(self.first, [0], lambda cell: cell.ch == "─"):
            self.assertEqual(cell.fg, box)
        row, column = self.first.find(BTOP["btop.cpu.title.number"])
        self.assertEqual(self.first.cell(row, column).fg, BTOP["btop.theme.hi_fg"])
        name = BTOP["btop.cpu.title.name"]
        row, column = self.first.find(name)
        for offset in range(len(name)):
            cell = self.first.cell(row, column + offset)
            self.assertEqual((cell.fg, cell.bold), (BTOP["btop.theme.title"], True), cell)

    def test_title_clock_and_interval(self):
        title = self.first.text(0)
        self.assertRegex(title, r"\d\d:\d\d:\d\d")
        self.assertIn(f"{BTOP['btop.cpu.title.interval.ms']}ms", title)

    def test_meter_blocks(self):
        allowed = {BTOP["btop.theme.meter_bg"]}.union(*(gradient(name) for name in monitors.BTOP_GRADIENTS))
        blocks = self.cells(self.first, range(ROWS), lambda cell: cell.ch == "■")
        self.assertTrue(blocks)
        self.assertTrue({cell.fg for _, _, cell in blocks} <= allowed)
        self.assertIn(BTOP["btop.theme.meter_bg"], {cell.fg for _, _, cell in blocks})

    def test_graph_cells_use_the_cpu_gradient(self):
        allowed = set(gradient("cpu")) | {BTOP["btop.theme.inactive_fg"]}
        area = range(1, self.title_row("²"))
        graph = self.cells(self.first, area, lambda cell: ord(cell.ch[:1] or " ") in BRAILLE)
        self.assertTrue(graph)
        stray = [(row, column, cell.fg) for row, column, cell in graph if cell.fg not in allowed]
        self.assertEqual(stray, [])

    def test_selected_row(self):
        selected = BTOP["btop.theme.selected_bg"]
        rows = {row for row, _, _ in self.cells(self.second, range(ROWS), lambda cell: cell.bg == selected)}
        self.assertEqual(len(rows), 1, rows)
        text = self.cells(self.second, rows, lambda cell: cell.bg == selected and cell.ch.isalnum())
        self.assertTrue(text)
        for _, _, cell in text:
            self.assertEqual((cell.fg, cell.bold), (BTOP["btop.theme.selected_fg"], True), cell)

    def test_no_swap_or_io_rows(self):
        memory = "\n".join(self.first.text(row) for row in range(self.title_row("²"), self.title_row("³")))
        self.assertNotIn("Swap", memory)
        self.assertNotIn("IO%", memory)

    def test_btop_does_not_rewrite_its_config(self):
        self.assertEqual(self.hash_before, self.hash_after)
        self.assertEqual(self.result["exit"], 0)

    def test_small_terminal_starts(self):
        cols, rows = SMALL
        result = capture(["btop"], cols, rows, snapshots=[FIRST], sends=[(FIRST + 1, "q")], timeout=10)
        self.assertEqual(result["exit"], 0)

    def test_second_install_changes_nothing_here(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "68-monitors")
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("  ok ") for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
