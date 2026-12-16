import re
import time
import unittest

from generate import shell
from tests.vm import ghostty as window, test_shell as cells, vm
from tests.vm.bench import first_install
from tests.vm.pictures import close_to, settle, shot

FFTERM, FETCH, GHOSTTY = cells.FFTERM, cells.FETCH, cells.GHOSTTY
FIXTURES = cells.FIXTURES
TABS = 4
WINDOW = (FFTERM["ffterm.session.window.width"], FFTERM["ffterm.session.window.height"])
CELL = (FFTERM["ffterm.session.cell.width"], FFTERM["ffterm.session.cell.height"])
TITLE_DIRECTORY = "/tmp/ichor-title/edge"
FIXTURE_SHELL = f"env HOME={FIXTURES.home} ZDOTDIR=$HOME XDG_CONFIG_HOME=$HOME/.config zsh -i"
SHELL_FROM_PASSWD = "getent passwd \"$(id -un)\" | cut -d: -f7"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
FOG_TOLERANCE = 40
CORE_TOLERANCE = 3
CORE_SEARCH = 30
CORE_REACH = 2
CAP_TOLERANCE = 2
GLYPH_GAP = 2
K8S_PROMPT = 4
DIRTY_PROMPT = 1


def setUpModule():
    first_install()
    vm.in_session(f"systemctl --user set-environment SHELL=$({SHELL_FROM_PASSWD})", check=True)
    FIXTURES.build()


def caption():
    found = window.windows(f'w.resourceClass === "{window.APP_CLASS}"')
    return found[0]["caption"] if found else None


def balanced_origin(frame):
    left, top = window.content_origin(frame, TABS)
    height = frame["y"] + frame["height"] - top
    return (round(left + (frame["width"] - cells.COLS * CELL[0]) / 2),
            round(top + (height - cells.ROWS * CELL[1]) / 2))


class Login(unittest.TestCase):
    def test_login_shell_is_zsh(self):
        self.assertTrue(vm.ssh(SHELL_FROM_PASSWD).stdout.strip().endswith("/usr/bin/zsh"))


class Title(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.close_all)
        vm.ssh(f"mkdir -p {TITLE_DIRECTORY}")
        window.open_window(None, WINDOW, cwd=TITLE_DIRECTORY)

    def shows(self, wanted):
        settle(lambda: caption() == wanted + shell.TITLE_SUFFIX, f"the caption {wanted!r}")

    def test_window_caption_is_the_directory_then_the_command(self):
        self.shows("edge")
        vm.type_text("sleep 30\n")
        self.shows("edge : sleep 30")
        vm.chord("ctrl", "c")
        self.shows("edge")


class NewTab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(None, WINDOW, tabs=TABS)
        settle(lambda: caption() == "~" + shell.TITLE_SUFFIX, "the last tab's first prompt")
        time.sleep(window.RENDER_SETTLE)
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("newtab")

    def test_new_tab_shows_the_mark_where_the_chart_puts_it(self):
        origin = balanced_origin(self.frame)
        left = FETCH["fffetch.mark.newtab.position.x_px"] // CELL[0] * CELL[0]
        top = FETCH["fffetch.mark.newtab.position.y_px"] // CELL[1] * CELL[1]
        centre = (origin[0] + left + FETCH["fffetch.mark.full.core.cx"], origin[1] + top + FETCH["fffetch.mark.full.core.cy"])
        art = FETCH["fffetch.mark.core.fill"]
        box = window.extent(self.picture, round(centre[0]) - CORE_SEARCH, round(centre[1]) - CORE_SEARCH,
                            2 * CORE_SEARCH, 2 * CORE_SEARCH, art, CORE_TOLERANCE)
        self.assertIsNotNone(box, f"no pixel within {CORE_TOLERANCE} of {art} near {centre}")
        seen = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        self.assertAlmostEqual(seen[0], centre[0], delta=CORE_REACH)
        self.assertAlmostEqual(seen[1], centre[1], delta=CORE_REACH)
        self.assertTrue(close_to(self.picture.pixel(round(seen[0]), round(seen[1])), art, CORE_TOLERANCE))


class Prompt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(None, WINDOW, tabs=TABS, cwd=FIXTURES.home, command=FIXTURE_SHELL)
        time.sleep(window.RENDER_SETTLE)
        cls.dotfiles = cls.prompt_at("dotfiles")
        cls.k8s = cls.prompt_at("work/platform/k8s")
        cls.origin = balanced_origin(cls.frame)

    @classmethod
    def prompt_at(cls, directory):
        for command in (f"cd ~/{directory}\n", "clear\n"):
            vm.type_text(command)
            time.sleep(window.RENDER_SETTLE)
        vm.pointer(*window.park(cls.frame))
        return shot(directory.rsplit("/", 1)[-1])

    def test_dirty_mark_leaves_the_arrow_where_the_chart_draws_it(self):
        fog = GHOSTTY["ghostty.prompt.arrow.color.fog"]
        left, top = self.origin
        lit = {x for x in range(left, left + cells.COLS * CELL[0]) for y in range(top, top + CELL[1])
               if close_to(self.dotfiles.pixel(x, y), fog, FOG_TOLERANCE)}
        arrow = window.clusters(lit, GLYPH_GAP)[-1]
        seen = int(((arrow[0] + arrow[-1]) / 2 - left) // CELL[0])
        chart = cells.text(cells.want(cells.CHART["session"][DIRTY_PROMPT]["left"]))
        self.assertEqual(seen, chart.index(cells.ARROW))

    def test_chip_caps_are_ash_semidiscs(self):
        ash = GHOSTTY["ghostty.prompt.chip.background.ash"]
        chip = cells.CHART["session"][K8S_PROMPT]["right"]
        first, last = cells.COLS - len(chip), cells.COLS - 1
        left, top = self.origin
        box = window.extent(self.k8s, left + (first - 1) * CELL[0], top, (len(chip) + 2) * CELL[0], CELL[1], ash, CAP_TOLERANCE)
        self.assertIsNotNone(box, f"no pixel within {CAP_TOLERANCE} of {ash} where the chip should be")
        self.assertEqual(((box[0] - left) // CELL[0], (box[2] - left) // CELL[0]), (first, last))
        middle = top + CELL[1] // 2
        cap_left = left + first * CELL[0]
        cap_right = left + last * CELL[0]
        for start in (cap_left, cap_right):
            width = sum(close_to(self.k8s.pixel(x, middle), ash, CAP_TOLERANCE) for x in range(start, start + CELL[0]))
            self.assertTrue(0 < width <= CELL[0], f"cap at {start} is {width} px wide")
        self.assertTrue(close_to(self.k8s.pixel(cap_left + CELL[0] - 1, middle), ash, CAP_TOLERANCE))
        self.assertTrue(close_to(self.k8s.pixel(cap_right, middle), ash, CAP_TOLERANCE))


class FetchRow(unittest.TestCase):
    OUTPUT = "/tmp/ichor-fetch-row"

    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.close_all)
        layout = "~/.config/ichor/shell/fastfetch/config.jsonc"
        vm.ssh(f"rm -f {cls.OUTPUT}")
        script = f"fastfetch -c {layout} --logo none --pipe > {cls.OUTPUT}; exec sleep 600"
        window.open_window(None, WINDOW, command=f"sh -c '{script}'")
        settle(lambda: vm.ssh(f"test -s {cls.OUTPUT}", check=False).returncode == 0, "fastfetch inside Ghostty")

    def test_ghostty_row_reads_the_ichor_font(self):
        reference = next(row for row in map(cells.want, cells.CHART["newtab"]["rows"])
                         if cells.opens_with(row, "│") and row[3][0] == cells.NERD["term"])
        _, value = cells.key_and_value_columns(reference)
        wanted = cells.text(reference[value:cells.WIDTH - 1]).strip()
        printed = ANSI.sub("", vm.ssh(f"cat {self.OUTPUT}").stdout)
        lines = [line for line in printed.splitlines() if line.lstrip("│ ").startswith(cells.NERD["term"])]
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("ghostty", lines[0])
        self.assertTrue(lines[0].rstrip("│ ").endswith(wanted), lines[0])


if __name__ == "__main__":
    unittest.main()
