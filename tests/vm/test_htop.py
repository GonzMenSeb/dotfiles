import re
import tomllib
import unittest

from generate.chart import load_surface
from generate.termchart import committed
from tests.vm import ghostty as window, vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pictures import close_to, runs, shot
from tests.vm.terminal import capture, file_hash, ghostty_colours, grids, section

HTOP = load_surface("htop")
GR = load_surface("gr")
DATA = committed()["htop"]
HERO = DATA["hero"]
ROLES = DATA["roles"]
COLS, ROWS = HTOP["htop.screen.cols"], HTOP["htop.screen.rows"]
HEADER_ROW = HTOP["htop.screen.colheader.row"]
FIRST_ROW = HTOP["htop.screen.procs.first_row"]
MARKER = HTOP["htop.colheader.sort.marker"]
PAD = HTOP["htop.screen.pad"]
HTOPRC = "~/.config/htop/htoprc"
VERSIONLOCK = "/etc/dnf/versionlock.toml"
LISTED = 'exec htop -p "$$,$PPID,1,$(pgrep -o -u root sshd)"'
BRAILLE = range(0x2800, 0x2900)
CAPTIONS = (("graph", "CPU"), ("tasks", "Tasks: "), ("load", "Load average: "), ("uptime", "Uptime: "),
            ("host", "Hostname: "), ("clock", "Time: "))
TREE_GLYPHS = "├└─"
SMALL = (80, 24)
STRIP_CAPTION = "ichor-htop"
STRIP_WINDOW = (1100, 900)
STRIP_SEARCH = 40
STRIP_INSET = 60
TOLERANCE = 3

colours = None


def setUpModule():
    global colours
    first_install()
    colours = ghostty_colours()


def paint(cell):
    return colours.fg(cell), colours.bg(cell)


def role_paint(role):
    return ROLES[role]["fg"], ROLES[role]["bg"]


class Htop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vm.ssh("sync && echo 3 | sudo tee /proc/sys/vm/drop_caches >/dev/null")
        cls.hash_before = file_hash(HTOPRC)
        cls.result = capture(["htop"], COLS, ROWS, snapshots=[3.0], sends=[(3.5, "q")], timeout=10)
        cls.listed = grids(capture(["sh", "-c", LISTED], COLS, ROWS, snapshots=[3.0], sends=[(3.5, "q")], timeout=10))[0]
        cls.hash_after = file_hash(HTOPRC)
        cls.grid = grids(cls.result)[0]
        cls.user = vm.ssh("id -un").stdout.strip()

    def assert_role(self, row, columns, role, grid=None):
        for column in columns:
            cell = (grid or self.grid).cell(row, column)
            self.assertEqual(paint(cell), role_paint(role), f"{role} at row {row} column {column}: {cell!r}")

    def test_ghostty_gives_the_htop_palette(self):
        self.assertEqual([c.lower() for c in colours.palette[:16]], [HTOP[f"htop.palette.{n}"] for n in range(16)])
        self.assertEqual(colours.foreground.lower(), HTOP["htop.term.fg"])
        self.assertEqual(colours.bold_color.lower(), HTOP["htop.term.fg.bold"])
        self.assertEqual(vm.ssh("infocmp xterm-ghostty >/dev/null", check=False).returncode, 0)

    def test_htop_is_new_enough_and_exits_cleanly(self):
        version = re.search(r"(\d+(?:\.\d+)+)", vm.ssh("htop --version").stdout).group(1)
        floor = HTOP["htop.files.htop.min_version"]
        self.assertGreaterEqual([int(n) for n in version.split(".")], [int(n) for n in floor.split(".")])
        self.assertEqual(self.result["exit"], 0)

    def test_header_row_and_sort_column(self):
        want = HERO[HEADER_ROW]["text"].replace(MARKER, " ").split()
        text = self.grid.text(HEADER_ROW)
        self.assertEqual(text.replace(MARKER, " ").split(), want)
        self.assert_role(HEADER_ROW, range(COLS), "HDR")
        arrow = text.index(MARKER)
        self.assertTrue(text[:arrow].endswith("CPU%"))
        self.assert_role(HEADER_ROW, [arrow], HTOP["htop.colheader.sort.attr"])

    def test_function_bar(self):
        last = ROWS - 1
        self.assertEqual(self.grid.text(last).rstrip(), HERO[last]["text"].rstrip())
        for column, role in enumerate(HERO[last]["roles"]):
            self.assert_role(last, [column], role)
        self.assertEqual((HERO[last]["roles"][0], HERO[last]["roles"][2]), (HTOP["htop.fbar.key.attr"], HTOP["htop.fbar.label.attr"]))
        self.assertIsNone(ROLES[HTOP["htop.fbar.key.attr"]]["bg"])

    def caption_end(self, key, caption):
        return HERO[HTOP[f"htop.screen.{key}.row"]]["text"].index(caption) + len(caption)

    def test_meter_column_two(self):
        for key, caption in CAPTIONS:
            row = HTOP[f"htop.screen.{key}.row"]
            column = HERO[row]["text"].index(caption)
            self.assertEqual(self.grid.text(row)[column:column + len(caption)], caption, key)
            self.assert_role(row, range(column, column + len(caption)), "MTXT")
        host_row, start = HTOP["htop.screen.host.row"], self.caption_end("host", "Hostname: ")
        value = self.grid.text(host_row)[start:].rstrip()
        self.assertTrue(value)
        self.assert_role(host_row, range(start, start + len(value)), "HOST")
        clock_row, start = HTOP["htop.screen.clock.row"], self.caption_end("clock", "Time: ")
        self.assertRegex(self.grid.text(clock_row)[start:start + 8], r"\d\d:\d\d:\d\d")
        self.assert_role(clock_row, range(start, start + 8), "CLOCK")
        load_row, start = HTOP["htop.screen.load.row"], self.caption_end("load", "Load average: ")
        text = self.grid.text(load_row)
        figures = re.findall(r"\d+\.\d\d", text[start:])
        self.assertEqual(len(figures), 3)
        for figure, role in zip(figures, ("L1", "L5", "L15")):
            at = text.index(figure, start)
            start = at + len(figure)
            self.assert_role(load_row, range(at, start), role)
        bottom = HTOP["htop.screen.graph.row"] + HTOP["htop.screen.graph.height"] - 1
        graph = [c for c, cell in enumerate(self.grid.cells[bottom]) if ord(cell.ch[:1] or " ") in BRAILLE]
        self.assertTrue(graph)
        self.assert_role(bottom, graph, "G2")

    def test_memory_and_cpu_bars(self):
        cpus = int(vm.ssh("nproc --all").stdout)
        row = 1 + -(-cpus // 2)
        text = self.grid.text(row)
        self.assertEqual(text[PAD:PAD + 3], "Mem")
        self.assert_role(row, range(PAD, PAD + 3), "MTXT")
        opening, closing = PAD + 3, text.index("]")
        self.assertEqual(text[opening], "[")
        self.assert_role(row, [opening, closing], "BBRD")
        self.assertEqual(text[opening + 1], "|")
        self.assert_role(row, [opening + 1], "M1")
        track = text.rindex("|", opening, closing) + 1
        self.assertEqual(text[track], " ")
        self.assert_role(row, [track], "BSHD")

    def test_process_rows(self):
        grid, header = self.listed, self.listed.text(HEADER_ROW)
        self.assert_role(FIRST_ROW, range(COLS), "SEL", grid)
        rows = [r for r in range(FIRST_ROW + 1, ROWS - 1) if grid.text(r).strip()]
        base = next(r for r in rows if re.search(r"(?:\s|─|\+)htop -p ", grid.text(r)))
        name = grid.text(base).index("htop -p ")
        self.assert_role(base, range(name, name + 4), "PBASE", grid)
        state = header.index(" S ") + 1
        self.assertEqual(grid.text(base)[state], "R")
        self.assert_role(base, [state], "RUN", grid)
        shadowed = next(r for r in rows if grid.text(r).split()[1:2] == ["root"])
        user = header.index("USER")
        self.assert_role(shadowed, range(user, user + 4), "PSHD", grid)
        self.assert_role(shadowed, [len(grid.text(shadowed).rstrip()) - 1], "PSHD", grid)
        command = header.index("Command")
        owned = [r for r in rows if self.user.startswith(grid.text(r).split()[1].rstrip("+"))]
        glyphs = [(r, c) for r in owned for c in range(command, COLS) if grid.cell(r, c).ch in TREE_GLYPHS]
        self.assertTrue(glyphs)
        for row, column in glyphs:
            self.assert_role(row, [column], "PTREE", grid)

    def test_the_ichor_build_is_installed_and_held(self):
        evr = vm.ssh("rpm -q --qf '%{EVR}' htop").stdout
        self.assertIn(".ichor1.", evr)
        lock = tomllib.loads(vm.ssh(f"sudo cat {VERSIONLOCK}").stdout)
        self.assertEqual({entry["name"]: entry["conditions"][0]["value"] for entry in lock["packages"]}.get("htop"), evr)

    def test_htop_does_not_rewrite_its_config(self):
        self.assertEqual(self.hash_before, self.hash_after)

    def test_small_terminal_starts(self):
        cols, rows = SMALL
        result = capture(["htop"], cols, rows, snapshots=[2.5], sends=[(3.0, "q")], timeout=10)
        self.assertEqual(result["exit"], 0)
        self.assertTrue(grids(result)[0].text(rows - 1).startswith("F1Help"))

    def test_the_strip_is_cyan_in_ghostty(self):
        try:
            frame = window.open_window(STRIP_CAPTION, STRIP_WINDOW, command="htop")
            picture = shot("htop-strip")
            x = frame["x"] + frame["width"] - STRIP_INSET
            bottom = frame["y"] + frame["height"]
            points = [(x, y) for y in range(bottom - STRIP_SEARCH, bottom)]
            found = runs(picture, points, lambda pixel: close_to(pixel, HTOP["htop.palette.6"], TOLERANCE))
        finally:
            window.close_all()
        self.assertEqual(len(found), 1, found)
        self.assertLessEqual(abs(found[0][1] - GR["gr.terminal.font.line_height"]), 1)

    def test_second_install_changes_nothing_here(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "68-monitors")
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("  ok ") for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
