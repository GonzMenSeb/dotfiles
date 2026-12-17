import base64
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import graphs
from generate.chart import load_surface
from generate.termchart import committed
from tests.term import kitty
from tests.vm import vm
from tests.vm.bench import first_install
from tests.vm.pictures import Picture, close_to
from tests.vm.terminal import capture, grids

GR = load_surface("gr")
SAMPLES = "/usr/local/share/ichor/graphs"
ICHOR_GP = "~/.config/gnuplot/ichor.gp"
WIDTH, HEIGHT = GR["gr.latency.image.width"], GR["gr.latency.image.height"]
SESSION = (148, 40)
COLOUR_TOLERANCE = 6
MIN_PIXELS = 20
ARTEFACTS = Path(__file__).resolve().parents[1] / "out"
CHART_IMAGE = re.compile(r'class="gr-six"[^>]*src="data:image/webp;base64,([A-Za-z0-9+/=]+)"')
BRAILLE = re.compile("[⠀-⣿]")
CHART_FRAMES = committed()["graphs"]
PANE = (GR["gr.braille.torus.cols"], GR["gr.braille.torus.rows"] + 1)
PEAK = GR["gr.braille.mesh.peak-marker.color"]
RED = GR["gr.canvas.red.rgb"]
RED_HEX = "#%02x%02x%02x" % tuple(int(part) for part in RED.split(","))
TRUECOLOUR = re.compile(r"#[0-9a-f]{6}")
LIT_AGREEMENT = 0.98
TORUS_STATUS = "torus  R 1.00  r 0.44"
PLAIN_TERM = "tmux-256color"
SHOW_CURSOR = b"\x1b[?25h"
KITTY_GRAPHICS = b"\x1b_G"


def setUpModule():
    first_install()


def png_file(data):
    handle = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    handle.write(data)
    handle.close()
    return handle.name


class Gnuplot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = capture(["gnuplot", "-e", f"load '{ICHOR_GP}'", "latency.gp"], *SESSION, timeout=20, cwd=SAMPLES)
        cls.raw = base64.b64decode(cls.result["raw"])
        cls.images = kitty.images(cls.raw)

    def picture(self):
        return Picture(png_file(self.images[0][1]))

    def test_kitty_image_is_the_chart_size(self):
        self.assertEqual(len(self.images), 1)
        keys, _ = self.images[0]
        self.assertEqual((keys["a"], keys["f"]), ("T", "100"))
        picture = self.picture()
        self.assertEqual((picture.width, picture.height), (WIDTH, HEIGHT))

    def test_it_scrolls_with_the_text(self):
        before = self.raw[:self.raw.index(b"\x1b_G")]
        self.assertNotIn(b"\x1b[2J", before)
        self.assertNotIn(b"\x1b[H", before)

    def test_image_colours(self):
        picture = self.picture()
        self.assertEqual(picture.pixel(2, 2), GR["gr.latency.background"])
        pixels = [picture.pixel(x, y) for y in range(picture.height) for x in range(picture.width)]
        for key in ("gr.latency.peak.color", "gr.latency.palette.blood.color"):
            near = [pixel for pixel in pixels if close_to(pixel, GR[key], COLOUR_TOLERANCE)]
            self.assertGreaterEqual(len(near), MIN_PIXELS, key)

    def test_side_by_side_with_the_charts_image_for_review(self):
        match = CHART_IMAGE.search((Path(__file__).resolve().parents[2] / "chart" / "terminal.html").read_text())
        ARTEFACTS.mkdir(exist_ok=True)
        chart, ours = ARTEFACTS / "latency-chart.webp", png_file(self.images[0][1])
        chart.write_bytes(base64.b64decode(match.group(1)))
        target = ARTEFACTS / "latency-side-by-side.png"
        subprocess.run(["convert", str(chart), "-resize", f"{WIDTH}x{HEIGHT}!", ours, "+append", str(target)], check=True)
        self.assertTrue(target.exists())

    def test_palette_function_hits_the_stops(self):
        for position, colour in graphs.palette_stops():
            command = f"load '{ICHOR_GP}'; set terminal dumb; set cbrange [0:1]; set print '-'; print sprintf('%06x', palette({position:g}))"
            printed = vm.ssh(f'gnuplot -e "{command}"').stdout.strip()
            self.assertTrue(close_to("#" + printed, colour, 1), (position, printed, colour))

    def test_block_braille_with_the_ichor_palette(self):
        command = f"load '{ICHOR_GP}'; set term block braille ansirgb size 73,30; splot 'p95.dat' with pm3d"
        drawn = vm.ssh(f'cd {SAMPLES} && gnuplot -e "{command}"').stdout
        self.assertRegex(drawn, BRAILLE)
        self.assertIn("\x1b[38;2;", drawn)


def lit(cell):
    return cell.ch != " " and ord(cell.ch) != 0x2800 and ord(cell.ch) in range(0x2800, 0x2900)


def red_cells(grid):
    return {(row, col) for row in range(PANE[1] - 1) for col in range(PANE[0]) if lit(grid.cell(row, col)) and grid.cell(row, col).fg == RED_HEX}


class Braille(unittest.TestCase):
    def test_torus_in_a_pty(self):
        result = capture(["python3", "bin/torus.py"], *PANE, snapshots=[1.5], sends=[(2.0, "q")], timeout=10)
        self.assertEqual(result["exit"], 0)
        grid = grids(result)[0]
        for row in range(PANE[1] - 1):
            for col in range(PANE[0]):
                cell = grid.cell(row, col)
                self.assertTrue(cell.ch == " " or ord(cell.ch) in range(0x2800, 0x2900), (row, col, cell))
                if lit(cell):
                    self.assertRegex(cell.fg, TRUECOLOUR, (row, col))
        self.assertTrue(grid.text(PANE[1] - 1).startswith(TORUS_STATUS))
        self.assertTrue(base64.b64decode(result["raw"]).endswith(SHOW_CURSOR))

    def test_mesh_still_in_a_pty(self):
        result = capture(["python3", f"{vm.ssh('printf %s $HOME').stdout}/bin/mesh.py", "p95.dat", "--still"], *PANE, snapshots=[1.0], cwd=SAMPLES, timeout=10)
        self.assertEqual(result["exit"], 0)
        grid = grids(result)[0]
        chart = CHART_FRAMES["mesh"]
        cells = [(row, col) for row in range(PANE[1] - 1) for col in range(PANE[0])]
        agree = sum(lit(grid.cell(row, col)) == bool(chart[row][col][0]) for row, col in cells)
        self.assertGreaterEqual(agree / len(cells), LIT_AGREEMENT)
        theirs = {(row, col) for row, col in cells if chart[row][col][1] == RED_HEX}
        ours = red_cells(grid)
        self.assertLessEqual(abs(len(ours) - len(theirs)), 2)
        for row, col in ours:
            self.assertTrue(any((row + dr, col + dc) in theirs for dr in (-1, 0, 1) for dc in (-1, 0, 1)), (row, col))
        found = grid.find(GR["gr.braille.mesh.peak-marker.glyph"])
        self.assertIsNotNone(found)
        self.assertEqual(grid.cell(*found).fg, PEAK)

    def test_plain_terminal(self):
        result = capture(["python3", "bin/torus.py", "--still"], *PANE, env={"TERM": PLAIN_TERM}, snapshots=[1.0], timeout=10)
        self.assertEqual(result["exit"], 0)
        self.assertNotIn(KITTY_GRAPHICS, base64.b64decode(result["raw"]))
        self.assertTrue(any(lit(cell) for row in grids(result)[0].cells for cell in row))

    def test_a_pipe_gets_one_frame(self):
        for command in ("python3 ~/bin/torus.py", "python3 ~/bin/mesh.py p95.dat"):
            drawn = vm.ssh(f"cd {SAMPLES} && {command} | cat").stdout
            self.assertEqual(len(drawn.splitlines()), PANE[1], command)
            self.assertNotIn("\x1b_G", drawn)


if __name__ == "__main__":
    unittest.main()
