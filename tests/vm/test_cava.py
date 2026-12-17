import unittest

from generate.chart import load_surface
from generate.termchart import committed
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.terminal import capture, grids, section

CAVA = load_surface("gr-cava")
RAMPS = committed()["cava"]["ramps"]
COLS, ROWS = CAVA["gr-cava.pane.columns"], CAVA["gr-cava.pane.rows"]
BARS = CAVA["gr-cava.pane.bars"]
SLEEP = CAVA["gr-cava.cava.config.sleep_timer"]
WIDTH, SPACING = CAVA["gr-cava.cava.config.bar_width"], CAVA["gr-cava.cava.config.bar_spacing"]
IDLE_HEAD = "▁"
NARROW = 80
NO_AUDIO_SERVER = "unix:/nonexistent"
EXIT_WITHIN = 5
FIFO = "/tmp/ichor-cava.fifo"
CONFIG = "~/.config/cava"
TOP_ROWS = 3


def setUpModule():
    first_install()


def fifo_copy(variant):
    path = f"/tmp/ichor-{variant}"
    vm.ssh(f"sed -e 's/^method = pulse$/method = fifo/' -e 's|^source = auto$|source = {FIFO}|' {CONFIG}/{variant} > {path}")
    return path


def run(variant, kind, snapshots, cols=COLS, timeout=None):
    return capture(["cava", "-p", fifo_copy(variant)], cols, ROWS, snapshots=snapshots, fifo=f"{FIFO}:{kind}",
                   timeout=timeout or max(snapshots) + 1)


def drawn(grid):
    return [(row, column, cell) for row, cells in enumerate(grid.cells) for column, cell in enumerate(cells) if cell.ch.strip()]


class Cava(unittest.TestCase):
    def assert_rows_follow(self, grid, ramp):
        for row, column, cell in drawn(grid):
            self.assertEqual(cell.fg, ramp[ROWS - 1 - row], (row, column, cell))

    def test_silence_draws_the_idle_floor(self):
        grid = grids(run("config", "silence", [2.0]))[0]
        heads = [column for row, column, cell in drawn(grid) if cell.ch == IDLE_HEAD]
        self.assertEqual(heads, list(range(0, BARS * (WIDTH + SPACING), WIDTH + SPACING)))
        self.assertEqual({row for row, _, _ in drawn(grid)}, {ROWS - 1})
        self.assert_rows_follow(grid, RAMPS["config"][str(ROWS)])

    def test_noise_colours_each_row_from_the_ramp(self):
        frames = grids(run("config", "noise", [2.0, 3.0, 4.0]))
        for grid in frames:
            self.assert_rows_follow(grid, RAMPS["config"][str(ROWS)])
        self.assertTrue(any(row < TOP_ROWS for grid in frames for row, _, _ in drawn(grid)))

    def test_silence_stops_drawing(self):
        first = run("config", "silence", [SLEEP + 0.5], timeout=SLEEP + 1)
        second = run("config", "silence", [SLEEP + 0.5], timeout=SLEEP + 3)
        self.assertEqual(len(first["raw"]), len(second["raw"]))

    def test_pulse_variant_ramp(self):
        grid = grids(run("config-pulse", "noise", [3.0]))[0]
        self.assert_rows_follow(grid, RAMPS["config-pulse"][str(ROWS)])

    def test_narrow_pane(self):
        grid = grids(run("config", "silence", [2.0], cols=NARROW))[0]
        heads = [column for _, column, cell in drawn(grid) if cell.ch == IDLE_HEAD]
        self.assertEqual(len(heads), (NARROW + SPACING) // (WIDTH + SPACING))

    def test_without_an_audio_server(self):
        result = capture(["cava"], COLS, ROWS, env={"PULSE_SERVER": NO_AUDIO_SERVER}, timeout=EXIT_WITHIN)
        self.assertIsNotNone(result["exit"], "cava is still running without an audio server")

    def test_second_install_changes_nothing_here(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "69-graphs")
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("  ok ") for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
