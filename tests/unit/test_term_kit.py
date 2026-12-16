import base64
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

from generate.chart import load_surface
from generate.termchart import committed
from tests.term import capture, kitty
from tests.term.ghostty import GhosttyColours, parse_show_config
from tests.term.grid import Cell, Grid
from tests.unit.helpers import REPO

HTOP = load_surface("htop")
DATA = committed()["htop"]
PALETTE = [HTOP[f"htop.palette.{n}"] for n in range(16)]
FG, FG_BOLD, BG = HTOP["htop.term.fg"], HTOP["htop.term.fg.bold"], HTOP["htop.term.bg"]
GREY = HTOP["htop.term.grey.index"]
HAS_PYTE = importlib.util.find_spec("pyte") is not None


def slot_cell(role):
    slot = DATA["slots"][role]
    foreground = "default" if slot["f"] is None else GREY if slot["f"] == "g" else slot["f"]
    background = "default" if slot["k"] is None else slot["k"]
    return Cell("x", foreground, background, slot["bold"])


class GhosttyRules(unittest.TestCase):
    def test_resolver_reproduces_the_chart_for_every_nord_role(self):
        colours = GhosttyColours(PALETTE, FG, BG, FG_BOLD)
        mismatches = [role for role, want in DATA["roles"].items()
                      if (colours.fg(slot_cell(role)), colours.bg(slot_cell(role))) != (want["fg"], want["bg"])]
        self.assertEqual(mismatches, [])

    def test_bright_bold_colour_loses_the_ivory_step(self):
        colours = GhosttyColours(PALETTE, FG, BG, "bright")
        self.assertEqual(colours.fg(slot_cell("CNORM")), FG)
        self.assertEqual(colours.fg(Cell("x", 1, "default", True)), PALETTE[1 + GREY])

    def test_without_a_bold_colour_bold_is_plain(self):
        colours = GhosttyColours(PALETTE, FG, BG, None)
        self.assertEqual(colours.fg(Cell("x", 1, "default", True)), PALETTE[1])
        self.assertEqual(colours.fg(slot_cell("CNORM")), FG)

    def test_rgb_equal_to_foreground_turns_bold_colour(self):
        colours = GhosttyColours(PALETTE, FG, BG, FG_BOLD)
        self.assertEqual(colours.fg(Cell("x", FG, "default", True)), FG_BOLD)
        self.assertEqual(colours.fg(Cell("x", FG, "default", False)), FG)
        self.assertEqual(colours.fg(Cell("x", PALETTE[3], "default", True)), PALETTE[3])

    def test_show_config_parser(self):
        palette = "".join(f"palette = {n}={colour}\n" for n, colour in enumerate(PALETTE))
        text = f"background = {BG}\nforeground = {FG}\n{palette}bold-color = {FG_BOLD}\nfont-size = 13\n"
        parsed = parse_show_config(text)
        self.assertEqual((parsed.palette, parsed.foreground, parsed.background, parsed.bold_color),
                         (PALETTE, FG, BG, FG_BOLD))
        self.assertEqual(parse_show_config(text.replace(FG_BOLD, "bright")).bold_color, "bright")
        self.assertIsNone(parse_show_config(text.replace(f"bold-color = {FG_BOLD}\n", "")).bold_color)


class KittyImages(unittest.TestCase):
    def test_chunks_join(self):
        data = bytes(range(200))
        encoded = base64.b64encode(data)
        first, second, third = encoded[:100], encoded[100:200], encoded[200:]
        stream = (b"before\x1b_Ga=T,f=100,m=1;" + first + b"\x1b\\" + b"\x1b_Gm=1;" + second + b"\x1b\\"
                  + b"\x1b_Gm=0;" + third + b"\x1b\\after")
        self.assertEqual(kitty.images(stream), [({"a": "T", "f": "100", "m": "1"}, data)])

    def test_separate_images_stay_separate(self):
        one = b"\x1b_Ga=T,i=1;" + base64.b64encode(b"one") + b"\x1b\\"
        two = b"\x1b_Ga=T,i=2;" + base64.b64encode(b"two") + b"\x1b\\"
        self.assertEqual([payload for _, payload in kitty.images(one + b"x" + two)], [b"one", b"two"])


class GridReading(unittest.TestCase):
    def test_round_trip(self):
        def row(text, fg="default"):
            return [[ch, fg, "default", False] for ch in text]

        obj = {"snapshots": [{"at": 0.0, "cells": [row("ab")]},
                             {"at": 1.0, "cells": [row("  PID USER"), [["日", 4, 6, True], ["", 4, 6, True], ["x", 1, "#112233", False]]]}]}
        grid = Grid.from_capture(obj)
        self.assertEqual(grid.text(0), "  PID USER")
        self.assertEqual(grid.text(1), "日x")
        self.assertEqual(grid.cell(1, 0), Cell("日", 4, 6, True))
        self.assertEqual(grid.cell(1, 2).bg, "#112233")
        self.assertEqual(grid.find("USER"), (0, 6))
        self.assertEqual(grid.find("x"), (1, 2))
        self.assertIsNone(grid.find("missing"))
        self.assertEqual((grid.row_of("  PID"), grid.row_of("PID"), grid.row_of("日")), (0, None, 1))
        self.assertEqual(Grid.from_capture(obj, 0).text(0), "ab")


class CaptureEncoding(unittest.TestCase):
    def test_colour_names_become_slots_from_pyte_graphics(self):
        if not HAS_PYTE:
            self.skipTest("pyte is not installed")
        from pyte import graphics
        slots = capture.slot_numbers(graphics.FG_ANSI, graphics.FG_AIXTERM)
        self.assertEqual(sorted(slots.values()), list(range(16)))
        self.assertEqual((slots["black"], slots["white"], slots["brightblack"], slots["brightwhite"]), (0, 7, 8, 15))
        self.assertEqual([capture.encode_colour(value, slots) for value in ("default", "red", "D9CFCF")],
                         ["default", 1, "#d9cfcf"])

    def test_command_line_escapes(self):
        self.assertEqual(capture.unescape(r"\e[0m\r\n\\x\q"), "\x1b[0m\r\n\\x\\q")


class FifoFeed(unittest.TestCase):
    def read_from(self, kind):
        path = os.path.join(tempfile.mkdtemp(), "audio")
        feeder = capture.FifoFeeder(path, kind)
        feeder.start()
        reader = os.open(path, os.O_RDONLY)
        try:
            data = b""
            while len(data) < 4000:
                data += os.read(reader, 4000)
        finally:
            os.close(reader)
            feeder.close()
        self.assertFalse(os.path.exists(path))
        return data

    def test_silence_is_zero_frames(self):
        self.assertEqual(set(self.read_from("silence")), {0})

    def test_noise_is_not(self):
        self.assertGreater(len(set(self.read_from("noise"))), 100)


@unittest.skipUnless(HAS_PYTE, "pyte is not installed")
class CaptureRuns(unittest.TestCase):
    def run_capture(self, argv, **kwargs):
        options = {"cols": 20, "rows": 4, "env": {}, "sends": [], "snapshots": [], "timeout": 10}
        return capture.capture(argv, **{**options, **kwargs})

    def test_cells_carry_slots_truecolour_and_bold(self):
        result = self.run_capture(["printf", r"\033[31mR\033[1;92mG\033[0m\033[38;2;217;207;207;48;2;1;2;3mT"], snapshots=[0.5])
        self.assertEqual(result["exit"], 0)
        cells = Grid.from_capture(result)
        self.assertEqual(cells.cell(0, 0), Cell("R", 1, "default", False))
        self.assertEqual(cells.cell(0, 1), Cell("G", 10, "default", True))
        self.assertEqual(cells.cell(0, 2), Cell("T", "#d9cfcf", "#010203", False))

    def test_a_program_still_running_at_the_timeout_is_stopped(self):
        started = time.monotonic()
        result = self.run_capture(["sleep", "30"], timeout=0.5, snapshots=[0.2, 9])
        self.assertIsNone(result["exit"])
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual([snapshot["at"] for snapshot in result["snapshots"]], [0.2, 9])

    def test_sent_bytes_reach_the_program_at_their_time(self):
        result = self.run_capture(["cat"], sends=[(0.3, b"hello\r")], snapshots=[0.1, 1.0], timeout=1.5)
        self.assertEqual((Grid.from_capture(result, 0).find("hello"), Grid.from_capture(result, 1).row_of("hello")), (None, 0))

    def test_a_fifo_is_fed_while_the_program_reads_it(self):
        path = os.path.join(tempfile.mkdtemp(), "audio")
        result = self.run_capture(["head", "-c", "4000", path], fifo=(path, "silence"), timeout=5)
        self.assertEqual(result["exit"], 0)
        self.assertFalse(os.path.exists(path))

    def test_a_kitty_image_survives_in_raw_and_not_on_the_screen(self):
        payload = base64.b64encode(b"png").decode()
        result = self.run_capture(["printf", rf"a\033_Ga=T,f=100;{payload}\033\\b"], snapshots=[0.5])
        self.assertEqual(Grid.from_capture(result).text(0).rstrip(), "ab")
        self.assertEqual([data for _, data in kitty.images(base64.b64decode(result["raw"]))], [b"png"])

    def test_the_command_line_prints_json(self):
        done = subprocess.run([sys.executable, "-m", "tests.term.capture", "--cols", "10", "--rows", "2", "--snapshot", "0.3",
                               "--timeout", "5", "--", "echo", "hi"], cwd=REPO, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(Grid.from_capture(json.loads(done.stdout)).text(0).rstrip(), "hi")


if __name__ == "__main__":
    unittest.main()
