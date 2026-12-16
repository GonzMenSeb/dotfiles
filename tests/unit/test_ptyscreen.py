import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from generate.chart import load_surface
from tests.vm import ptyscreen

TOKENS = ptyscreen.tokens()
HAS_PYTE = importlib.util.find_spec("pyte") is not None
APC = b"\x1b_Ga=T,f=100,t=f;L3RtcC94\x1b\\"


class Resolve(unittest.TestCase):
    def test_ansi_slots_are_the_token_palette(self):
        for number, hex_ in enumerate(TOKENS["ansi"]):
            for given in (("ansi", number), ["ansi", number]):
                self.assertEqual(ptyscreen.resolve(given, "fg"), hex_)
                self.assertEqual(ptyscreen.resolve(given, "bg"), hex_)

    def test_default_foreground_is_the_terminal_colour_and_default_background_is_nothing(self):
        self.assertEqual(ptyscreen.resolve("default", "fg"), load_surface("ghostty")["ghostty.chrome.term.color"])
        self.assertIsNone(ptyscreen.resolve("default", "bg"))

    def test_truecolour_passes_through_in_lower_case(self):
        self.assertEqual(ptyscreen.resolve("#D9CFCF", "fg"), "#d9cfcf")

    def test_bad_input_is_an_error(self):
        with self.assertRaises(ValueError):
            ptyscreen.resolve("default", "border")
        with self.assertRaises(ValueError):
            ptyscreen.resolve(["rgb", 1], "fg")


class ApcStripping(unittest.TestCase):
    def feed(self, chunks):
        apc = ptyscreen.ApcFilter()
        return b"".join(apc.feed(chunk) for chunk in chunks), apc.commands

    def test_the_command_is_recorded_and_removed(self):
        passed, commands = self.feed([b"ab" + APC + b"cd"])
        self.assertEqual((passed, commands), (b"abcd", ["Ga=T,f=100,t=f;L3RtcC94"]))

    def test_any_split_point_gives_the_same_result(self):
        whole = b"\x1b[31mab" + APC + b"cd\x1b[0m" + APC
        for cut in range(len(whole) + 1):
            with self.subTest(cut=cut):
                passed, commands = self.feed([whole[:cut], whole[cut:]])
                self.assertEqual(passed, b"\x1b[31mabcd\x1b[0m")
                self.assertEqual(commands, ["Ga=T,f=100,t=f;L3RtcC94"] * 2)

    def test_other_escape_sequences_pass_through(self):
        text = b"\x1b[1;31mx\x1b]2;t\x07\x1b(B"
        self.assertEqual(self.feed([text]), (text, []))

    def test_an_escape_at_the_end_of_a_chunk_is_not_lost(self):
        self.assertEqual(self.feed([b"a\x1b", b"[0mb"]), (b"a\x1b[0mb", []))


class Environment(unittest.TestCase):
    def test_nothing_is_inherited_from_the_ssh_session(self):
        leaking = {"SSH_CONNECTION": "1 2 3 4", "SSH_CLIENT": "1 2 3", "SSH_TTY": "/dev/pts/1", "TMUX": "x", "TERM_PROGRAM": "tmux"}
        with mock.patch.dict(os.environ, leaking):
            env = ptyscreen.child_env({"HOME": "/fixture"})
        self.assertEqual(set(env), {"PATH", "USER", "LOGNAME", "TERM", "COLORTERM", "LANG", "XDG_RUNTIME_DIR", "HOME"})
        self.assertEqual((env["TERM"], env["COLORTERM"], env["LANG"]), ("xterm-ghostty", "truecolor", "C.UTF-8"))
        self.assertEqual(env["PATH"], "/usr/local/bin:/usr/bin")
        self.assertEqual(env["XDG_RUNTIME_DIR"], f"/run/user/{os.getuid()}")

    def test_the_scripts_own_variables_win(self):
        env = ptyscreen.child_env({"TERM": "dumb", "TERM_PROGRAM": "ghostty"})
        self.assertEqual((env["TERM"], env["TERM_PROGRAM"]), ("dumb", "ghostty"))


class Colours(unittest.TestCase):
    def test_sixteen_colour_forms_are_ansi_slots(self):
        for attrs, want in (
            ((31,), {"fg": ("ansi", 1)}),
            ((97,), {"fg": ("ansi", 15)}),
            ((44,), {"bg": ("ansi", 4)}),
            ((100,), {"bg": ("ansi", 8)}),
            ((38, 5, 9), {"fg": ("ansi", 9)}),
            ((48, 5, 0), {"bg": ("ansi", 0)}),
        ):
            with self.subTest(attrs=attrs):
                self.assertEqual(ptyscreen.sgr_updates(attrs), want)

    def test_truecolour_and_defaults(self):
        self.assertEqual(ptyscreen.sgr_updates((38, 2, 1, 2, 255)), {"fg": "#0102ff"})
        self.assertEqual(ptyscreen.sgr_updates((39,)), {"fg": "default"})
        self.assertEqual(ptyscreen.sgr_updates((0,)), {"fg": "default", "bg": "default"})
        self.assertEqual(ptyscreen.sgr_updates(()), {"fg": "default", "bg": "default"})

    def test_later_attributes_in_one_sequence_win_and_the_rest_are_consumed(self):
        self.assertEqual(ptyscreen.sgr_updates((1, 31, 48, 5, 200, 94)), {"fg": ("ansi", 12)})
        self.assertEqual(ptyscreen.sgr_updates((31, 38, 5, 200)), {})
        self.assertEqual(ptyscreen.sgr_updates((38, 5, 200, 42)), {"bg": ("ansi", 2)})


def row_text(grid, row):
    return "".join(cell[0] for cell in grid[row])


@unittest.skipUnless(HAS_PYTE, "pyte is not installed on this host")
class OnAPty(unittest.TestCase):
    PRINT = ("printf '\\033[31mR\\033[0m\\033[38;5;9mB\\033[48;5;4mG\\033[0m\\033[38;2;1;2;3mT\\033[0m"
             "\\033_Ga=T,f=100;AAAA\\033\\\\ \\033]2;one\\007x\\342\\200\\213y\\n'; "
             "echo \"[${SSH_CONNECTION-unset}]\"; read line; printf 'after %s\\n' \"$line\"")

    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="ichor-pty-test-")
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)

    def run_script(self, steps, argv=None, **extra):
        script = {"cols": 40, "rows": 8, "argv": argv or ["sh", "-c", self.PRINT], "env": {"HOME": str(self.work)},
                  "cell": [8, 20], "steps": steps, **extra}
        with mock.patch.dict(os.environ, {"SSH_CONNECTION": "1 2 3 4"}):
            return ptyscreen.run(script)

    def test_cells_colours_titles_apc_and_zero_width_marks(self):
        result = self.run_script([{"expect": "xy"}, {"send": "go\r", "expect": "after go", "before": f"touch {self.work}/ran"}])
        grid = result["screens"][0]
        self.assertEqual(row_text(grid, 0).rstrip(), "RBGT xy")
        self.assertEqual(grid[0][0], ["R", ["ansi", 1], "default", False])
        self.assertEqual(grid[0][1][1:3], [["ansi", 9], "default"])
        self.assertEqual(grid[0][2][1:3], [["ansi", 9], ["ansi", 4]])
        self.assertEqual(grid[0][3][1:3], ["#010203", "default"])
        self.assertEqual(grid[0][5][0], "x")
        self.assertEqual(result["zero_width"][0][0], 1)
        self.assertEqual(sum(result["zero_width"][0][1:]), 0)
        self.assertEqual(result["apc"], ["Ga=T,f=100;AAAA"])
        self.assertEqual(result["titles"], ["one"])
        self.assertEqual(result["unmatched"], [])
        self.assertTrue((self.work / "ran").exists())
        self.assertIn("after go", "".join(row_text(result["screens"][1], row) for row in range(8)))

    def test_the_ssh_session_never_reaches_the_child(self):
        result = self.run_script([{"expect": "xy"}])
        self.assertEqual(row_text(result["screens"][0], 1).rstrip(), "[unset]")

    def test_the_window_has_the_scripts_size_before_the_child_starts(self):
        result = self.run_script([{"expect": "8 40"}], argv=["sh", "-c", "stty size; sleep 1"])
        grid = result["screens"][0]
        self.assertEqual(row_text(grid, 0).split(), ["8", "40"])
        self.assertEqual((len(grid), len(grid[0])), (8, 40))

    def test_an_expectation_that_never_matches_is_reported_not_raised(self):
        result = self.run_script([{"expect": "never printed", "timeout": 1}])
        self.assertEqual(result["unmatched"], [0])

    def test_a_failing_before_command_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, r"step 0.*exited 3"):
            self.run_script([{"before": "exit 3"}])


if __name__ == "__main__":
    unittest.main()
