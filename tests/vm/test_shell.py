import json
import re
import unittest

from generate import shell
from generate.chart import load_surface
from generate.shellchart import FIXTURE, NERD
from tests.vm import vm
from tests.vm.bench import first_install
from tests.vm.ptyfixture import ROOT, Fixture
from tests.vm.ptyscreen import DEFAULT, resolve

CHART = json.loads(FIXTURE.read_text())
FFTERM = load_surface("ffterm")
FETCH = load_surface("fffetch")
GHOSTTY = load_surface("ghostty")
FIXTURES = Fixture()
SCRIPT = "~/dotfiles/tests/vm/ptyscreen.py"
COLS, ROWS = FFTERM["ffterm.session.grid.cols"], FFTERM["ffterm.session.grid.rows"]
CELL = [FETCH["fffetch.cell.width"], FETCH["fffetch.cell.height"]]
ARROW = GHOSTTY["ghostty.prompt.arrow.glyph"]
DIRTY = GHOSTTY["ghostty.prompt.dirty.glyph"]
ERROR = GHOSTTY["ghostty.prompt.error.glyph"]
SPECIAL = {"{dot}": DIRTY, "{cap-left}": shell.CAP_LEFT, "{cap-right}": shell.CAP_RIGHT}
BLANK_CELL = [" ", None, None, False]
WIDTH = FETCH["fffetch.panel.width"]
FULL_INDENT = FETCH["fffetch.newtab.panel.indent"]
TEXT_INDENT = FETCH["fffetch.text.panel.indent"]
SPLIT_INDENT = FETCH["fffetch.split.right.indent"]
FRAME = "│╭╰├╮╯┤"
RULE_ROW = re.compile(r"^[╭├]─ (\w+) ─")
STARTUP_TIMEOUT = 40
NARROW_COLS = 99
SLEEP_SECONDS = 14
EXIT_CODE = 3

DESKTOP_VARIABLES = ("WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE")

guest_home = ""
desktop_env = {}


def setUpModule():
    global guest_home, desktop_env
    first_install()
    vm.ssh("rpm -q python3-pyte >/dev/null || sudo dnf install -y -q python3-pyte")
    guest_home = vm.ssh("echo $HOME").stdout.strip()
    desktop_env = {name: value for name in DESKTOP_VARIABLES if (value := vm.in_session(f"printenv {name}"))}
    FIXTURES.build()


def prompts(count):
    return f"(?s)({re.escape(ARROW)}.*){{{count}}}"


def pty_script(steps, cols=COLS, argv=("zsh", "-i"), env=None, cwd=None):
    return {
        "cols": cols,
        "rows": ROWS,
        "argv": list(argv),
        "cwd": cwd or FIXTURES.home,
        "cell": CELL,
        "env": {"HOME": FIXTURES.home, "ZDOTDIR": guest_home, "XDG_CONFIG_HOME": f"{guest_home}/.config", **desktop_env, **(env or {})},
        "steps": steps,
    }


def run_pty(script):
    reply = vm.ssh(f"python3 {SCRIPT} <<'PTY_SCRIPT'\n{json.dumps(script)}\nPTY_SCRIPT").stdout
    return json.loads(reply)


def glyph(char):
    if char in SPECIAL:
        return SPECIAL[char]
    if char.startswith("{icon:"):
        return NERD[char[len("{icon:"):-1]]
    return char


def want(cells):
    return [(glyph(cell[0]), resolve(cell[1] or DEFAULT, "fg"), resolve(cell[2] or DEFAULT, "bg")) for cell in cells]


def got(cells):
    return [(cell[0], resolve(cell[1], "fg"), resolve(cell[2], "bg")) for cell in cells]


def text(cells):
    return "".join(cell[0] for cell in cells)


def differences(wanted, seen):
    return [(column, a, b) for column, (a, b) in enumerate(zip(wanted, seen))
            if a[0] != b[0] or a[2] != b[2] or (a[0] != " " and a[1] != b[1])]


def chart_row(left, right, cols):
    gap = [BLANK_CELL] * (cols - len(left) - len(right)) if right else []
    return [*left, *gap, *right]


def last_prompt_row(grid):
    return max(y for y, row in enumerate(grid) if any(cell[0] == ARROW for cell in row))


class Pty(unittest.TestCase):
    def assertRow(self, wanted, seen, what=""):
        wanted = want(wanted)
        wanted += want([BLANK_CELL] * (len(seen) - len(wanted)))
        seen = got(seen)
        self.assertEqual(text(seen), text(wanted), what)
        self.assertEqual(differences(wanted, seen), [], what)

    def run_steps(self, steps, **options):
        result = run_pty(pty_script(steps, **options))
        self.assertEqual(result["unmatched"], [], "steps whose expectation never showed on the screen")
        return result


class Prompt(Pty):
    def setUp(self):
        FIXTURES.build()

    def test_anatomy_rows_match_the_chart(self):
        f = FIXTURES
        runs = [
            (f.k8s, [{"before": f"{f.ahead(f.k8s)} && {f.dirty(f.k8s, 'deploy.yaml')}", "expect": prompts(1)},
                     {"send": f"sleep {SLEEP_SECONDS}\r", "expect": prompts(2), "timeout": 2 * SLEEP_SECONDS}]),
            (f.edge, [{"expect": prompts(1)}, {"send": f"(exit {EXIT_CODE})\r", "expect": prompts(2)}]),
            (f.k8s, [{"before": f.use_context("prod-co"), "expect": prompts(1)}, {"send": "true\r", "expect": prompts(2)}]),
        ]
        for case, (cwd, steps) in zip(CHART["anatomy"], runs):
            with self.subTest(left=text(want(case["left"]))):
                FIXTURES.build()
                result = self.run_steps(steps, cols=case["cols"], cwd=cwd)
                grid = result["screens"][-1]
                row = grid[last_prompt_row(grid)]
                self.assertRow(chart_row(case["left"], case["right"], case["cols"]), row)
                if case["right"]:
                    self.assertNotEqual(row[case["cols"] - 1][0], " ")

    def test_session_prompts_match_the_chart(self):
        f = FIXTURES
        moves = [
            {},
            {"send": "cd ~/dotfiles\r"},
            {"send": "true\r"},
            {"before": f.commit_all(f.dotfiles), "send": "true\r"},
            {"send": "cd ~/work/platform/k8s\r"},
            {"send": "true\r"},
            {"before": f.use_context("prod-co"), "send": "true\r"},
            {"send": "true\r"},
            {"send": "cd ../terraform/edge\r"},
            {"send": f"sleep {SLEEP_SECONDS}\r", "timeout": 2 * SLEEP_SECONDS},
            {"send": f"(exit {EXIT_CODE})\r"},
        ]
        self.assertEqual(len(moves), len(CHART["session"]))
        steps = [{"expect": prompts(number + 1), "timeout": STARTUP_TIMEOUT, **move} for number, move in enumerate(moves)]
        result = self.run_steps(steps, cwd=FIXTURES.home)
        for number, (case, grid) in enumerate(zip(CHART["session"], result["screens"])):
            with self.subTest(prompt=number, typed=case["cmd"]):
                self.assertRow(chart_row(case["left"], case["right"], case["cols"]), grid[last_prompt_row(grid)])

    def test_one_mark_for_three_dirty_states(self):
        result = self.run_steps([{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}], cwd=FIXTURES.dotfiles)
        grid = result["screens"][0]
        row = last_prompt_row(grid)
        self.assertEqual(text(grid[row]).count(DIRTY), 1)
        self.assertLessEqual(result["zero_width"][0][row], len(shell.PROMPT_STATES))

    def test_right_prompt_is_flush_and_vanishes_when_empty(self):
        steps = [{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}, {"send": f"cd {FIXTURES.k8s}\r", "expect": prompts(2)}]
        result = self.run_steps(steps, cwd=FIXTURES.home)
        empty, chipped = result["screens"]
        row = empty[last_prompt_row(empty)]
        after_prompt = got(row[text(row).index(ARROW) + 2:])
        self.assertEqual({cell[0] for cell in after_prompt}, {" "})
        self.assertEqual({cell[2] for cell in after_prompt}, {None})
        row = chipped[last_prompt_row(chipped)]
        self.assertEqual(row[COLS - 1][0], shell.CAP_RIGHT)

    def test_titles_from_the_hook(self):
        steps = [{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}, {"send": "sleep 1\r", "expect": prompts(2)}]
        titles = self.run_steps(steps, cwd=FIXTURES.k8s)["titles"]
        at_prompt = "k8s" + shell.TITLE_SUFFIX
        running = "k8s : sleep 1" + shell.TITLE_SUFFIX
        self.assertIn(running, titles)
        self.assertLess(titles.index(at_prompt), titles.index(running))
        self.assertEqual(titles[-1], at_prompt)


def opens_with(row, char):
    return bool(row) and row[0][0] == char


def framed(grid, indent):
    return [y for y, row in enumerate(grid) if row[indent][0] == "│"]


def key_and_value_columns(cells):
    key = next(column for column in range(4, len(cells)) if cells[column][0] != " ")
    gap = next(column for column in range(key, len(cells)) if cells[column][0] == " ")
    return key, next(column for column in range(gap, len(cells)) if cells[column][0] != " ")


def title_marks(cells):
    content = text(cells)
    first, at = len(content) - len(content.lstrip()), content.index("@")
    return first, [cells[column][1] for column in (first, at, at + 1)]


class Fetch(Pty):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(lambda: vm.ssh(f"rm -f {ROOT}.stderr"))
        script = pty_script([{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}], argv=("sh", "-c", f"exec zsh -i 2>{ROOT}.stderr"),
                            env={"TERM_PROGRAM": "ghostty"})
        cls.panel = run_pty(script)
        cls.stderr = vm.ssh(f"cat {ROOT}.stderr").stdout
        cls.grid = cls.panel["screens"][0]

    def panel_cells(self, row, indent=FULL_INDENT):
        return got(self.grid[row][indent:indent + WIDTH])

    def test_new_tab_prints_the_full_panel_once(self):
        self.assertEqual(self.panel["unmatched"], [])
        self.assertEqual(len(self.panel["apc"]), 1)
        control = dict(pair.split("=") for pair in self.panel["apc"][0][1:].split(";")[0].split(","))
        box = {"a": "T", "f": "100", "t": "f", "c": str(FETCH["fffetch.mark.box.cols"]), "r": str(FETCH["fffetch.mark.box.rows"])}
        self.assertEqual({key: control.get(key) for key in box}, box)
        rows = framed(self.grid, FULL_INDENT)
        self.assertTrue(rows)
        reference = [want(row) for row in CHART["newtab"]["rows"] if opens_with(row, "│")]
        columns = {key_and_value_columns(row) for row in reference}
        self.assertEqual(len(columns), 1, "the chart's own framed rows disagree on where key and value start")
        key, value = columns.pop()
        for row in rows:
            cells = self.panel_cells(row)
            with self.subTest(row=text(cells)):
                self.assertEqual(cells[WIDTH - 1][0], "│")
                for column in (key, value):
                    self.assertEqual(cells[column - 1][0], " ")
                    self.assertNotEqual(cells[column][0], " ")

    def test_rules_title_and_palette_match_the_chart(self):
        newtab = CHART["newtab"]["rows"]
        names = {RULE_ROW.match(text(want(row))).group(1): number for number, row in enumerate(newtab) if RULE_ROW.match(text(want(row)))}
        found = {}
        for y in range(len(self.grid)):
            match = RULE_ROW.match(text(self.panel_cells(y)))
            if match:
                found[match.group(1)] = y
        self.assertEqual(set(found), set(names))
        for name, y in found.items():
            with self.subTest(rule=name):
                self.assertRow(newtab[names[name]], self.grid[y][FULL_INDENT:FULL_INDENT + WIDTH])
        bottom = next(y for y in range(len(self.grid)) if self.panel_cells(y)[0][0] == "╰")
        self.assertRow(next(row for row in newtab if opens_with(row, "╰")), self.grid[bottom][FULL_INDENT:FULL_INDENT + WIDTH])
        palette = next(y for y in range(len(self.grid)) if "▀" in text(self.panel_cells(y)))
        reference = newtab[-1]
        self.assertRow(reference, self.grid[palette][FULL_INDENT:FULL_INDENT + len(reference)])
        self.assertEqual(title_marks(self.panel_cells(0)), title_marks(want(newtab[0])))

    def test_prompt_follows_both_the_panel_and_the_mark_and_shows_no_failure(self):
        palette = next(y for y in range(len(self.grid)) if "▀" in text(self.grid[y]))
        mark_rows = FETCH["fffetch.mark.newtab.position.y_px"] // CELL[1] + FETCH["fffetch.mark.box.rows"]
        prompt = last_prompt_row(self.grid)
        after = max(palette + 1, mark_rows)
        self.assertIn(prompt, (after, after + 1))
        self.assertFalse(any(ERROR in text(row) for row in self.grid))



class FetchWithoutRows(Pty):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(lambda: vm.ssh(f"rm -f {ROOT}.stderr"))
        if vm.ssh("test -e /usr/bin/podman", check=False).returncode == 0:
            vm.ssh("install -m 644 /dev/null /tmp/ichor-no-podman && sudo mount --bind /tmp/ichor-no-podman /usr/bin/podman")
            cls.addClassCleanup(lambda: vm.ssh("sudo umount /usr/bin/podman; rm -f /tmp/ichor-no-podman"))
        script = pty_script([{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}], argv=("sh", "-c", f"exec zsh -i 2>{ROOT}.stderr"),
                            env={"TERM_PROGRAM": "ghostty"})
        cls.panel = run_pty(script)
        cls.stderr = vm.ssh(f"cat {ROOT}.stderr").stdout
        cls.grid = cls.panel["screens"][0]

    def test_missing_rows_leave_the_frame_intact(self):
        self.assertEqual(vm.ssh("sh -c 'test ! -e /data && ! command -v podman && ! command -v tailscale'", check=False).returncode, 0)
        self.assertEqual(self.stderr, "")
        everything = "\n".join(text(row) for row in self.grid)
        for key in ("/data", "podman", "tailnet"):
            self.assertNotIn(key, everything)
        for row in framed(self.grid, FULL_INDENT):
            self.assertEqual(self.grid[row][FULL_INDENT + WIDTH - 1][0], "│")


class Layouts(Pty):
    def test_narrow_split_prints_the_compact_layout(self):
        result = self.run_steps([{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}], cols=NARROW_COLS,
                                env={"TERM_PROGRAM": "ghostty"})
        grid = result["screens"][0]
        self.assertFalse(any(char in text(row) for row in grid for char in FRAME))
        missing = [folder for folder in ("/data",) if vm.ssh(f"test -e {folder}", check=False).returncode]
        palette = next(y for y, row in enumerate(grid) if "▀" in text(row))
        self.assertEqual(palette + 1, len(CHART["compact"]) - len(missing))
        for y in range(palette + 1):
            content = text(grid[y])
            if content.strip():
                self.assertEqual(len(content) - len(content.lstrip()), SPLIT_INDENT, content)
        reference = CHART["compact"][-1]
        self.assertRow(reference, grid[palette][SPLIT_INDENT:SPLIT_INDENT + len(reference)])

    def test_tmux_ssh_and_herdr_get_braille(self):
        cases = ({"TERM_PROGRAM": "ghostty", "TMUX": "/tmp/x"}, {"TERM_PROGRAM": "ghostty", "SSH_CONNECTION": "1"}, {"TERM_PROGRAM": "herdr"})
        top = FETCH["fffetch.mark.text.position.y_px"] // CELL[1]
        left = FETCH["fffetch.mark.text.position.x_px"] // CELL[0]
        first = CHART["marks"]["braille"]["cells"][0]
        wanted = [[" " if bits == 0 else chr(0x2800 + bits), FETCH[f"fffetch.braille.color.{colour}"] if bits else None, None, False]
                  for bits, colour in first]
        for env in cases:
            with self.subTest(env=env):
                result = self.run_steps([{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}], env=env)
                grid = result["screens"][0]
                self.assertEqual(result["apc"], [])
                self.assertRow(wanted, grid[top][left:left + len(wanted)])
                rows = framed(grid, TEXT_INDENT)
                self.assertTrue(rows)
                for row in rows:
                    self.assertEqual(grid[row][TEXT_INDENT + WIDTH - 1][0], "│")

    def test_nested_shell_and_scripts_print_nothing(self):
        steps = [{"expect": prompts(1), "timeout": STARTUP_TIMEOUT}, {"send": "zsh -i\r", "expect": prompts(2), "timeout": STARTUP_TIMEOUT},
                 {"send": "zsh -c true\r", "expect": prompts(3)}]
        result = self.run_steps(steps, env={"TERM_PROGRAM": "ghostty"})
        for grid in result["screens"]:
            self.assertEqual(sum(text(row).count("╭") for row in grid), 1)
        self.assertEqual(len(result["apc"]), 1)
        grid = result["screens"][-1]
        typed = max(y for y, row in enumerate(grid) if "zsh -c true" in text(row))
        self.assertIn(ARROW, text(grid[typed + 1]))


if __name__ == "__main__":
    unittest.main()
