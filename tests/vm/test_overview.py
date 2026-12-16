import json
import math
import unittest

from generate import overview
from generate.look import channels as css_channels
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pictures import luminance, settle, shot

OUTPUTS = 3
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s "


class InputPlumbing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_input_reaches_the_guest(self):
        vm.pointer(1000, 300)
        self.assertEqual(vm.cursor(), (1000, 300))
        vm.key("tap", "shift")
        self.assertEqual(vm.cursor(), (1000, 300))

    def test_pointer_reaches_every_output(self):
        found = vm.outputs()
        self.assertEqual(len(found), OUTPUTS)
        for output in found:
            target = (output["x"] + output["width"] // 2, output["y"] + output["height"] // 2)
            vm.pointer(*target)
            self.assertEqual(vm.cursor(), target)


class Fork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_fork_is_installed_loaded_and_the_stock_effect_is_not(self):
        self.assertEqual(vm.in_session(EFFECTS + "ichor_overview"), "b true")
        self.assertEqual(vm.in_session(EFFECTS + "overview"), "b false")
        self.assertEqual(vm.ssh("rpm -q ichor-overview", check=False).returncode, 0)
        self.assertRegex(vm.ssh("dnf5 versionlock list").stdout, r"(?m)^Package name: ichor-overview$")
        journal = vm.in_session("journalctl --user -b -t kwin_wayland --no-pager")
        self.assertNotIn("Failed to load overview", journal)


def primary_centre():
    output = next(o for o in vm.outputs() if o["primary"])
    return output["x"] + output["width"] // 2, output["y"] + output["height"] // 2


def centre_grey():
    return luminance(shot("centre").pixel(*primary_centre()))


def overview_watch():
    before = centre_grey()
    return lambda: abs(centre_grey() - before) > 8


class Handover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_meta_w_belongs_to_the_fork(self):
        self.assertEqual(vm.owner_of("Meta+W"), "Overview")
        opened = overview_watch()
        vm.invoke_shortcut("Overview")
        settle(opened, "the overview opening")
        vm.invoke_shortcut("Overview")
        settle(lambda: not opened(), "the overview closing")

    def test_top_left_corner_opens_the_overview(self):
        opened = overview_watch()
        vm.pointer(1, 1)
        settle(opened, "the overview opening from the corner")
        vm.key("tap", "esc")
        settle(lambda: not opened(), "the overview closing")

    def test_second_install_changes_nothing(self):
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertIn("ichor: session changed=0", output)


METRICS = overview.metrics()
FLOOR, _ = css_channels(METRICS["floor"])
SHADE, SHADE_ALPHA = css_channels(METRICS["shade"])
WALLPAPER_OPACITY = METRICS["wallpaperOpacity"]
PATCH = 12
INSET = 10
TOLERANCE = 4
PANES = (("ichor-pane-0", "#c05030"), ("ichor-pane-1", "#30a060"), ("ichor-pane-2", "#3050c0"),
         ("ichor-pane-3", "#c0a030"), ("ichor-pane-4", "#a030c0"))
PANE_SPOTS = ((60, 120), (360, 160), (660, 200))


def place_panes():
    found = vm.outputs()
    primary = next(o for o in found if o["primary"])
    others = [o for o in found if not o["primary"]]
    spots = {}
    for (title, _), (dx, dy) in zip(PANES, PANE_SPOTS):
        spots[title] = (primary["x"] + dx, primary["y"] + dy)
    for (title, _), output in zip(PANES[len(PANE_SPOTS):], others):
        spots[title] = (output["x"] + 60, output["y"] + 120)
    for title, colour in PANES:
        vm.in_session(f"(nohup python3 ~/dotfiles/tests/vm/panes.py {title} '{colour}' >/tmp/{title}.log 2>&1 &)")
    settle(lambda: all(vm.window_info(title) for title, _ in PANES), "the panes")
    script = (f"const spots = {json.dumps(spots)}; for (const w of workspace.windowList()) {{ const at = spots[w.caption]; "
              "if (at) w.frameGeometry = {x: at[0], y: at[1], width: w.frameGeometry.width, height: w.frameGeometry.height}; }")
    vm.kwin_script(script, "ichor-panes")


def patches(output):
    x, y, width, height = output["x"], output["y"], output["width"], output["height"]
    top = y + height - INSET - PATCH
    return [(x + INSET, top), (x + width // 3, top), (x + 2 * width // 3, top), (x + width - INSET - PATCH, top)]


def edge_pixels(output):
    x, y, width, height = output["x"], output["y"], output["width"], output["height"]
    return [(x + 2, y + height // 2), (x + width - 3, y + height // 2), (x + width // 2, y + height - 3)]


def chart_dimmed(base):
    return [SHADE_ALPHA * SHADE[i] + (1 - SHADE_ALPHA) * (WALLPAPER_OPACITY * base[i] + (1 - WALLPAPER_OPACITY) * FLOOR[i])
            for i in range(3)]


def deviation(picture, x, y):
    values = [luminance(picture.pixel(x + dx, y + dy)) for dx in range(PATCH) for dy in range(PATCH)]
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


class Wallpaper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        place_panes()
        cls.outputs = vm.outputs()
        cls.baseline = shot("baseline")
        probe = patches(cls.outputs[0])[0]
        before = luminance(cls.baseline.pixel(*probe))
        seen = []

        def steady():
            value = luminance(shot("steady").pixel(*probe))
            done = bool(seen) and abs(value - seen[-1]) < 1 and abs(value - before) > 8
            seen.append(value)
            return done

        vm.invoke_shortcut("Overview")
        settle(steady, "the overview settling")
        cls.overview = shot("overview")

    @classmethod
    def tearDownClass(cls):
        vm.invoke_shortcut("Overview")
        vm.in_session("pkill -f '[t]ests/vm/panes.py'")

    def assertDimmed(self, base, seen, where):
        for channel, (want, got) in enumerate(zip(chart_dimmed(base), seen)):
            self.assertLessEqual(abs(want - got), TOLERANCE, f"{where} channel {channel}: want {want:.1f}, got {got:.1f}")

    def test_every_monitor_is_dimmed_to_the_chart_formula(self):
        for output in self.outputs:
            for x, y in patches(output):
                self.assertDimmed(self.baseline.mean(x, y, PATCH, PATCH), self.overview.mean(x, y, PATCH, PATCH),
                                  f"{output['name']} patch {(x, y)}")

    def test_the_wallpaper_runs_to_every_edge(self):
        for output in self.outputs:
            for x, y in edge_pixels(output):
                self.assertDimmed(self.baseline.mean(x, y, 1, 1), self.overview.mean(x, y, 1, 1), f"{output['name']} edge {(x, y)}")

    def test_the_wallpaper_is_not_blurred(self):
        scale = (1 - SHADE_ALPHA) * WALLPAPER_OPACITY
        for output in self.outputs:
            textured = [(x, y, deviation(self.baseline, x, y)) for x, y in patches(output)]
            textured = [(x, y, base) for x, y, base in textured if base > 1]
            self.assertTrue(textured, f"{output['name']} has no textured patch in the baseline")
            for x, y, base in textured:
                self.assertAlmostEqual(deviation(self.overview, x, y) / (base * scale), 1, delta=0.15)
