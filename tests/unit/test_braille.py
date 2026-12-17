import contextlib
import fcntl
import importlib
import json
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
import unittest.mock
from pathlib import Path

from generate import graphs, termchart
from generate.chart import load_surface
from generate.termchart import committed
from tests.unit.helpers import REPO

GR = load_surface("gr")
SGR = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
RED = GR["gr.braille.mesh.peak-marker.color"]
CHART = {name: committed()["graphs"][name] for name in ("torus", "mesh")}
COLS, ROWS = GR["gr.braille.torus.cols"], GR["gr.braille.torus.rows"]
BITS_AGREE, LIT_AGREE = 0.995, 0.98
WAIT = 20
INDEPENDENT = ("PATH", "HOME")

TMP = braille = torus = mesh = None


def setUpModule():
    global TMP, braille, torus, mesh
    TMP = Path(tempfile.mkdtemp(prefix="ichor-graphs-"))
    for script in (REPO / "graphs").glob("*.py"):
        shutil.copy(script, TMP)
    (TMP / "chartvalues.py").write_text(graphs.script_values())
    (TMP / "p95.dat").write_text(graphs.p95_dat())
    sys.path.insert(0, str(TMP))
    braille, torus, mesh = (importlib.import_module(name) for name in ("braille", "torus", "mesh"))


def tearDownModule():
    sys.path.remove(str(TMP))
    for name in ("braille", "torus", "mesh", "chartvalues"):
        sys.modules.pop(name, None)
    shutil.rmtree(TMP, ignore_errors=True)


def rgb(colour):
    return [int(colour[at:at + 2], 16) for at in (1, 3, 5)]


def agreement(got, want, same):
    pairs = [(g, w) for got_row, want_row in zip(got, want) for g, w in zip(got_row, want_row)]
    return sum(same(g, w) for g, w in pairs) / len(pairs)


def widest_colour_gap(got, want):
    pairs = [(g, w) for got_row, want_row in zip(got, want) for g, w in zip(got_row, want_row) if g[0] and w[0]]
    return max(max(abs(a - b) for a, b in zip(rgb(g[1]), rgb(w[1]))) for g, w in pairs)


def red_cells(cells):
    return {(row, col) for row, line in enumerate(cells) for col, (_, colour) in enumerate(line) if colour == RED}


def script(name, *arguments, env=None, **options):
    environment = {key: os.environ[key] for key in INDEPENDENT if key in os.environ}
    return subprocess.run([sys.executable, str(TMP / f"{name}.py"), *arguments], env={**environment, **(env or {})},
                          capture_output=True, text=True, cwd=TMP, **options)


class Pty:
    def __init__(self, name, *arguments, rows=24, cols=80, env=None):
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        environment = {key: os.environ[key] for key in INDEPENDENT if key in os.environ}
        self.process = subprocess.Popen([sys.executable, str(TMP / f"{name}.py"), *arguments], stdin=slave, stdout=slave,
                                        stderr=slave, env={**environment, **(env or {})}, cwd=TMP, close_fds=True)
        os.close(slave)
        self.master, self.output = master, b""

    def read(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.process.poll() is None:
            self.drain(0.05)
        self.drain(0.05)
        return self.output.decode()

    def drain(self, timeout):
        while select.select([self.master], [], [], timeout)[0]:
            try:
                chunk = os.read(self.master, 65536)
            except OSError:
                return
            if not chunk:
                return
            self.output += chunk
            timeout = 0

    def send(self, text):
        os.write(self.master, text.encode())

    def close(self):
        with contextlib.suppress(ProcessLookupError):
            self.process.kill()
        self.process.wait()
        os.close(self.master)


class Frames(unittest.TestCase):
    def test_torus_matches_the_chart(self):
        got = torus.frame(GR["gr.torus.reduced-motion.t"], COLS, ROWS)
        self.assertGreaterEqual(agreement(got, CHART["torus"], lambda g, w: g[0] == w[0]), BITS_AGREE)
        self.assertLessEqual(widest_colour_gap(got, CHART["torus"]), 1)

    def test_mesh_matches_the_chart(self):
        got = mesh.frame(GR["gr.mesh.reduced-motion.t"], COLS, ROWS, mesh.analytic)
        self.assertGreaterEqual(agreement(got, CHART["mesh"], lambda g, w: g[0] == w[0]), BITS_AGREE)
        self.assertLessEqual(widest_colour_gap(got, CHART["mesh"]), 1)
        self.assertEqual(red_cells(got), red_cells(CHART["mesh"]))

    def test_the_surface_is_the_charts_at_every_sampled_hour_and_weekday(self):
        for hour, row in enumerate(committed()["graphs"]["lat"]):
            for day, value in enumerate(row):
                self.assertAlmostEqual(mesh.analytic(float(hour), float(day)), value, places=9)

    @unittest.skipUnless(shutil.which("node"), "node is not installed on this host")
    def test_the_surface_is_the_charts_at_every_point_the_mesh_draws(self):
        asked = []
        mesh.frame(GR["gr.mesh.reduced-motion.t"], COLS, ROWS, lambda h, d: asked.append((h, d)) or 0)
        lat = termchart.excerpt("const lat=", "function mesh(")
        program = f"{lat}\nconst at = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(at.map(([h, d]) => lat(h, d))));"
        answers = json.loads(subprocess.run(["node", "-e", program], input=json.dumps(asked), capture_output=True,
                                            text=True, check=True).stdout)
        self.assertGreater(len(answers), 10000)
        self.assertLess(max(abs(mesh.analytic(h, d) - want) for (h, d), want in zip(asked, answers)), 1e-9)


class Status(unittest.TestCase):
    def test_torus_status(self):
        self.assertEqual(braille.status_line(torus.status(GR["gr.braille.torus.fps"], COLS, ROWS)).replace(braille.RESET, "")
                         .replace(braille.GREY, ""),
                         "torus  R 1.00  r 0.44   24 fps   146 × 120 dots   q quit")

    def test_mesh_status(self):
        line = braille.status_line(mesh.status("p95.dat", mesh.read_p95(TMP / "p95.dat")))
        self.assertEqual(SGR.sub("", line), "p95.dat  24 × 7   hidden lines   ● Wed 10:00  233 ms")
        self.assertIn(braille.truecolour(rgb(RED)) + "●", line)

    def test_status_is_cut_to_the_window(self):
        line = braille.status_line([("\x1b[90m", "abcdef"), ("", "ghijkl")], 8)
        self.assertEqual(SGR.sub("", line), "abcdefgh")


class Canvas(unittest.TestCase):
    def test_the_nearest_dot_colours_the_cell(self):
        canvas = braille.Canvas(2, 1)
        canvas.put(0, 0, 0.1, (10, 20, 30))
        canvas.put(1, 3, 0.9, (200, 100, 50))
        canvas.put(0, 1, 0.5, (1, 1, 1))
        self.assertEqual(canvas.cells()[0][0], (0x01 | 0x02 | 0x80, "#c86432"))
        self.assertEqual(canvas.cells()[0][1], (0, None))

    def test_dots_outside_the_canvas_are_dropped(self):
        canvas = braille.Canvas(1, 1)
        for x, y in ((-1.5, 0), (0, -1.5), (2, 0), (0, 4)):
            canvas.put(x, y, 1, (1, 2, 3))
        self.assertEqual(canvas.cells(), [[(0, None)]])

    def test_a_colour_is_written_only_when_it_changes(self):
        row = [(1, "#112233"), (1, "#112233"), (0, None), (1, "#445566")]
        text = braille.encode([row])
        self.assertEqual(text.count("\x1b[38;2;"), 2)
        self.assertEqual(SGR.sub("", text), "⠁⠁ ⠁")
        self.assertTrue(text.endswith(braille.RESET))

    def test_a_redraw_moves_up_over_the_previous_frame(self):
        frame = [[(1, "#112233")], [(0, None)]]
        self.assertTrue(braille.encode(frame, frame).startswith("\r\x1b[2A"))

    def test_ramp_ends_and_middle(self):
        stops = ((0, 0, 0), (100, 100, 100), (200, 0, 0))
        self.assertEqual(braille.ramp(stops, -1), (0, 0, 0))
        self.assertEqual(braille.ramp(stops, 2), (200, 0, 0))
        self.assertEqual(braille.ramp(stops, 0.5), (100, 100, 100))


class Motion(unittest.TestCase):
    def kdeglobals(self, text):
        home = Path(tempfile.mkdtemp(prefix="ichor-kde-"))
        self.addCleanup(shutil.rmtree, home, True)
        (home / "kdeglobals").write_text(text)
        return {"XDG_CONFIG_HOME": str(home)}

    def reduced(self, env):
        with unittest.mock.patch.dict(os.environ, env):
            return braille.reduced_motion()

    def test_instant_animation_speed_is_reduced_motion(self):
        self.assertTrue(self.reduced(self.kdeglobals("[KDE]\nAnimationDurationFactor=0\n")))
        self.assertTrue(self.reduced(self.kdeglobals("[KDE]\nAnimationDurationFactor=0.0\n")))

    def test_other_speeds_and_odd_files_are_not(self):
        self.assertFalse(self.reduced(self.kdeglobals("[KDE]\nAnimationDurationFactor=0.5\n")))
        self.assertFalse(self.reduced(self.kdeglobals("[General]\nname=100%\nname=twice\nAnimationDurationFactor=0\n")))
        self.assertFalse(self.reduced(self.kdeglobals("no section here\n")))
        self.assertFalse(self.reduced({"XDG_CONFIG_HOME": "/nonexistent"}))

    def test_kdeglobals_with_percent_signs_and_repeated_keys_still_reads(self):
        text = "[Colors:View]\nBackgroundNormal=10,10,10\nBackgroundNormal=11,11,11\n[General]\nTerminalApplication=a %u\n[KDE]\nAnimationDurationFactor=0\n"
        self.assertTrue(self.reduced(self.kdeglobals(text)))


class Commands(unittest.TestCase):
    def test_not_a_tty_prints_one_frame(self):
        for name, arguments in (("torus", ()), ("mesh", ("p95.dat",))):
            started = time.monotonic()
            result = script(name, *arguments, timeout=WAIT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertLess(time.monotonic() - started, 2, name)
            self.assertEqual(len(result.stdout.splitlines()), ROWS + 1, name)
            self.assertNotIn("\x1b_G", result.stdout)
            self.assertNotIn("\x1b[?25", result.stdout)

    def test_dot_count_follows_the_size(self):
        result = script("torus", "--size", "40x12", timeout=WAIT)
        self.assertEqual(len(result.stdout.splitlines()), 13)
        self.assertIn("80 × 48 dots", result.stdout)

    def test_a_still_frame_that_fills_the_terminal_does_not_scroll_it(self):
        for name, arguments in (("mesh", ("p95.dat", "--still")), ("torus", ("--still",))):
            run = Pty(name, *arguments, rows=ROWS + 1, cols=COLS)
            self.addCleanup(run.close)
            self.assertEqual(run.read(WAIT).count("\n"), ROWS, name)
            self.assertEqual(run.process.wait(1), 0)

    def test_a_still_frame_smaller_than_the_terminal_ends_on_a_fresh_line(self):
        run = Pty("mesh", "p95.dat", "--still", "--size", "40x10", rows=ROWS + 1, cols=COLS)
        self.addCleanup(run.close)
        self.assertEqual(run.read(WAIT).count("\n"), 11)

    def test_a_small_terminal_gets_a_frame_that_fits_it(self):
        run = Pty("torus", "--still", rows=24, cols=80)
        self.addCleanup(run.close)
        lines = [SGR.sub("", line) for line in run.read(WAIT).splitlines()]
        self.assertEqual(run.process.wait(1), 0)
        self.assertEqual(len(lines), 24)
        self.assertTrue(all(len(line) <= 80 for line in lines))
        self.assertIn("160 × 92 dots", lines[-1])

    def test_still_draws_one_frame_and_exits(self):
        run = Pty("mesh", "p95.dat", "--still")
        self.addCleanup(run.close)
        run.read(WAIT)
        self.assertEqual(run.process.wait(1), 0)
        self.assertNotIn("\x1b[?25l", run.output.decode())

    def test_reduced_motion_in_kdeglobals_draws_one_frame_and_exits(self):
        home = Path(tempfile.mkdtemp(prefix="ichor-kde-"))
        self.addCleanup(shutil.rmtree, home, True)
        (home / "kdeglobals").write_text("[KDE]\nAnimationDurationFactor=0\n")
        run = Pty("torus", env={"XDG_CONFIG_HOME": str(home)})
        self.addCleanup(run.close)
        run.read(WAIT)
        self.assertEqual(run.process.wait(1), 0)

    def test_q_quits_and_gives_the_terminal_back(self):
        run = Pty("torus", env={"XDG_CONFIG_HOME": "/nonexistent"})
        self.addCleanup(run.close)
        run.read(1.0)
        self.assertIsNone(run.process.poll())
        self.assertIn("\x1b[?25l", run.output.decode())
        run.send("q")
        run.read(5)
        self.assertEqual(run.process.wait(2), 0)
        self.assertTrue(run.output.decode().endswith("\x1b[?25h"))

    def test_interrupt_and_terminate_give_the_terminal_back_too(self):
        for signal_number in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal_number):
                run = Pty("mesh", "p95.dat", env={"XDG_CONFIG_HOME": "/nonexistent"})
                self.addCleanup(run.close)
                run.read(1.0)
                run.process.send_signal(signal_number)
                run.read(5)
                self.assertEqual(run.process.wait(2), 0)
                self.assertTrue(run.output.decode().endswith("\x1b[?25h"))

    def test_a_missing_data_file_says_so(self):
        result = script("mesh", "nothing.dat", timeout=WAIT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("nothing.dat", result.stderr)


class Sources(unittest.TestCase):
    def test_scripts_hold_no_chart_literals(self):
        for path in (REPO / "graphs").glob("*.py"):
            if path.name == "chartvalues.py":
                continue
            text = path.read_text()
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", text), path.name)
            for literal in ("0.44", "0.55", "3.6", "215"):
                self.assertNotIn(literal, text, f"{path.name}: {literal}")

    def test_chartvalues_is_generated_not_committed(self):
        self.assertIn("graphs/chartvalues.py", (REPO / ".gitignore").read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
