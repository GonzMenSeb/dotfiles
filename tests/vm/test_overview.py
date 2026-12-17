import json
import math
import re
import unittest

from generate import overview
from generate.chart import load_surface
from generate.look import channels as css_channels, css_shadow, px
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pictures import box_of, close_to, css_alpha, luminance, runs, settle, shot

OUTPUTS = 3
OPENED = 3
OVERVIEW = load_surface("overview")
WINDOWS = load_surface("windows")
GEOMETRY = load_surface("geometry")
HOT_CORNERS = {"top-left": (0, 0)}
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

    def test_a_kwin_mismatch_refuses_the_fork(self):
        kwin = vm.ssh("rpm -q --qf '%{EVR}' kwin").stdout.strip()
        self.assertIn(f"kwin = {kwin}", vm.ssh("rpm -q --requires ichor-overview").stdout.splitlines())


def overview_watch():
    before = shot("before")
    return lambda: before.drift(shot("now")) > OPENED


class Handover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_meta_w_belongs_to_the_fork(self):
        self.assertEqual(vm.owner_of(OVERVIEW["overview.shortcut"]), "Overview")
        opened = overview_watch()
        vm.invoke_shortcut("Overview")
        settle(opened, "the overview opening")
        vm.invoke_shortcut("Overview")
        settle(lambda: not opened(), "the overview closing")

    def test_top_left_corner_opens_the_overview(self):
        opened = overview_watch()
        vm.push_edge(HOT_CORNERS[OVERVIEW["overview.hot_corner"]], (4, 4))
        settle(opened, "the overview opening from the corner")
        vm.key("tap", "esc")
        settle(lambda: not opened(), "the overview closing")

    def test_second_install_rebuilds_nothing(self):
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertRegex(output, r"ichor: system changed=0 ok=\d+")
        self.assertIn("ichor: session changed=0", output)
        self.assertIn("ichor-overview (cached)", output)
        self.assertNotIn("built ichor-overview", output)


class Hotplug(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def restore(self, output):
        vm.kscreen(f"output.{output['name']}.enable")
        vm.kscreen(f"output.{output['name']}.position.{output['x']},{output['y']}")
        settle(lambda: len(vm.outputs()) == OUTPUTS, "the output coming back")

    def test_unplugging_an_output_in_the_overview_does_not_crash(self):
        third = max((o for o in vm.outputs() if not o["primary"]), key=lambda o: o["x"])
        pid = vm.ssh("pgrep -x kwin_wayland").stdout.strip()
        opened = overview_watch()
        vm.invoke_shortcut("Overview")
        settle(opened, "the overview opening")
        self.addCleanup(vm.wait_until, lambda: False, 3)
        self.addCleanup(lambda: vm.key("tap", "esc"))
        self.addCleanup(self.restore, third)
        vm.kscreen(f"output.{third['name']}.disable")
        settle(lambda: len(vm.outputs()) == OUTPUTS - 1, "the output going away")
        vm.wait_until(lambda: False, 3)
        self.assertEqual(vm.ssh("pgrep -x kwin_wayland").stdout.strip(), pid)
        self.assertEqual(vm.in_session(EFFECTS + "ichor_overview"), "b true")


FLOOR, _ = css_channels(GEOMETRY["geometry.wallpaper.backing_fill"])
SHADE, SHADE_ALPHA = css_channels(OVERVIEW["overview.shade.color"])
WALLPAPER_OPACITY = OVERVIEW["overview.wallpaper.opacity.main"]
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
    return spots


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


def open_overview(baseline):
    seen = []

    def steady():
        drift = baseline.drift(shot("steady"))
        done = bool(seen) and abs(drift - seen[-1]) < 0.3 and drift > OPENED
        seen.append(drift)
        return done

    vm.invoke_shortcut("Overview")
    settle(steady, "the overview settling")
    return shot("overview")


class Wallpaper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        place_panes()
        cls.outputs = vm.outputs()
        cls.baseline = shot("baseline")
        cls.overview = open_overview(cls.baseline)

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


TITLEBAR = WINDOWS["windows.titlebar.height"]
PANE_WIDTH = 640
RING = OVERVIEW["overview.window.hover.ring_color"]
RING_TOLERANCE = 6
RING_RADIUS = WINDOWS["windows.frame.corner_radius"] + OVERVIEW["overview.window.hover.ring_width"]
LABEL_ROW = OVERVIEW["overview.window.label.icon.size"]
ICON_MARGIN = 3
SHADOW_COLUMNS = range(10, 35)
WINDOW_SHADOW = css_shadow(WINDOWS["windows.frame.shadow.inactive"])
DROP = css_shadow(overview.shadow_layers(OVERVIEW["overview.window.shadow"])[1])


class Frame:
    def __init__(self, picture, output, colour):
        self.swatch = box_of(picture, (output["x"], output["y"], output["x"] + output["width"], output["y"] + output["height"]), colour, RING_TOLERANCE)
        left, top, right, bottom = self.swatch
        self.scale = (right - left) / PANE_WIDTH
        self.left, self.top, self.right, self.bottom = left, top - round(TITLEBAR * self.scale), right, bottom
        self.width, self.height = self.right - self.left, self.bottom - self.top

    def centre(self):
        return (self.left + self.right) // 2, (self.top + self.bottom) // 2

    def ring_runs(self, picture, side):
        reach = range(1, OVERVIEW["overview.window.hover.ring_width"] + 8)
        mid_x, mid_y = (self.left + self.right) // 2, (self.top + self.bottom) // 2
        points = {"top": [(mid_x, self.top - k) for k in reach], "bottom": [(mid_x, self.bottom + k - 1) for k in reach],
                  "left": [(self.left - k, mid_y) for k in reach], "right": [(self.right + k - 1, mid_y) for k in reach]}[side]
        return runs(picture, points, lambda colour: close_to(colour, RING, RING_TOLERANCE))

    def ring_outer_radius(self, picture):
        radius, width = RING_RADIUS, OVERVIEW["overview.window.hover.ring_width"]
        centre = (self.left - width + radius, self.top - width + radius)
        reach = radius + 5
        while reach > 0:
            x, y = round(centre[0] - reach / math.sqrt(2)), round(centre[1] - reach / math.sqrt(2))
            if close_to(picture.pixel(x, y), RING, RING_TOLERANCE):
                return reach
            reach -= 0.25
        return None


def lit_runs(flags):
    found, start = [], None
    for index, flag in enumerate(flags + [False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            found.append((start, index - start))
            start = None
    return found


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        cls.output = next(o for o in vm.outputs() if o["primary"])
        cls.clean = shot("clean")
        place_panes()
        vm.pointer(cls.output["x"] + cls.output["width"] - 30, cls.output["y"] + cls.output["height"] - 30)
        cls.resting = open_overview(cls.clean)
        cls.first, cls.second = (Frame(cls.resting, cls.output, colour) for _, colour in PANES[:2])
        vm.pointer(*cls.first.centre())
        settle(lambda: cls.first.ring_runs(shot("hover"), "top"), "the hover ring")
        cls.hovered = shot("hovered")

    @classmethod
    def tearDownClass(cls):
        vm.invoke_shortcut("Overview")
        vm.in_session("pkill -f '[t]ests/vm/panes.py'")

    def test_hover_ring_is_3px_blood(self):
        for side in ("top", "bottom", "left", "right"):
            found = self.first.ring_runs(self.hovered, side)
            self.assertTrue(found, side)
            self.assertLessEqual(found[0][0], 1, side)
            self.assertAlmostEqual(found[0][1], OVERVIEW["overview.window.hover.ring_width"], delta=1, msg=side)
        self.assertAlmostEqual(self.first.ring_outer_radius(self.hovered), RING_RADIUS, delta=1.5)

    def test_unhovered_windows_have_no_ring(self):
        self.assertEqual(self.second.ring_runs(self.hovered, "top"), [])

    def test_label_colours(self):
        for frame, picture, colour in ((self.first, self.hovered, OVERVIEW["overview.window.label.color.hover"]), (self.second, self.hovered, OVERVIEW["overview.window.label.color.rest"])):
            top = frame.bottom + OVERVIEW["overview.window.label.margin_top"]
            centre = (frame.left + frame.right) // 2
            pixels = [picture.pixel(x, y) for x in range(centre - 20, centre + 40) for y in range(top, top + LABEL_ROW)]
            self.assertTrue(close_to(max(pixels, key=luminance), colour, 12), colour)

    def test_label_row_geometry(self):
        frame = self.second
        top = frame.bottom + OVERVIEW["overview.window.label.margin_top"]
        found = lit_runs([any(abs(luminance(self.hovered.pixel(x, y)) - luminance(self.hovered.pixel(frame.left, y))) > 20 for y in range(top, top + LABEL_ROW))
                           for x in range(frame.left, frame.right)])
        icon, caption = found[0], next(run for run in found[1:] if run[0] >= found[0][0] + LABEL_ROW)
        self.assertAlmostEqual(caption[0] - icon[0], OVERVIEW["overview.window.label.icon.size"] + OVERVIEW["overview.window.label.gap"], delta=2)
        rows = [y for y in range(top - 4, top + LABEL_ROW + 4)
                if any(abs(luminance(self.hovered.pixel(frame.left + icon[0] + dx, y)) - luminance(self.hovered.pixel(frame.left, y))) > 20 for dx in range(icon[1]))]
        ink = max(rows) - min(rows) + 1
        self.assertLessEqual(ink, OVERVIEW["overview.window.label.icon.size"])
        self.assertGreaterEqual(ink, OVERVIEW["overview.window.label.icon.size"] - ICON_MARGIN)

    def test_card_shadow_follows_the_chart_css(self):
        frame = self.second
        window = {key: value * frame.scale if key != "alpha" else value for key, value in WINDOW_SHADOW.items()}
        size = (frame.width, frame.height)
        for below in (4, 16, 28):
            y = frame.bottom + below
            columns = [frame.left + frame.width * share // 100 for share in SHADOW_COLUMNS]
            expected = sum(luminance("#" + "".join(f"{round(v):02x}" for v in chart_dimmed(self.clean.mean(x, y, 1, 1)))) for x in columns)
            measured = 1 - sum(luminance(self.hovered.pixel(x, y)) for x in columns) / expected
            want = sum(1 - (1 - css_alpha(DROP, size, (x - frame.left, frame.height + below)))
                       * (1 - css_alpha(window, size, (x - frame.left, frame.height + below))) for x in columns) / len(columns)
            self.assertAlmostEqual(measured, want, delta=0.05, msg=f"{below}px below")

    def test_there_is_no_close_button(self):
        frame = self.first
        corner = [(x, y) for x in range(frame.right - 30, frame.right - RING_RADIUS) for y in range(frame.top + 1, frame.top + 30)]
        added = [point for point in corner if luminance(self.hovered.pixel(*point)) - luminance(self.resting.pixel(*point)) > 20]
        self.assertEqual(added, [])


DESKTOPS = 4
ACTIVE = OVERVIEW["overview.strip.active.ring_color"]
SEARCH_FILL, SEARCH_FILL_ALPHA = css_channels(OVERVIEW["overview.search.background"])
LIT = 8
BORDER_LIT = 30
RING_LIT = 20
TILE_SLACK = 4
SEARCH_GAP = OVERVIEW["overview.search.y"] - (OVERVIEW["overview.screen.main.strip.y"] + OVERVIEW["overview.strip.thumb.height"])
SEARCH_PADDING = px(OVERVIEW["overview.search.padding"])[1]


def unit(output):
    return OVERVIEW["overview.screen.right.strip.scale"] if output["height"] > output["width"] else 1


def scaled(value, output):
    return round(value * unit(output))


def row_of(output):
    return output["y"] + OVERVIEW["overview.screen.main.strip.y"] + scaled(OVERVIEW["overview.strip.thumb.height"], output) // 2


def backdrop(picture, output, row):
    values = sorted(luminance(picture.pixel(output["x"] + dx, row)) for dx in range(8, 48))
    return values[len(values) // 2]


def lit(picture, x, y, reference, threshold=LIT):
    return abs(luminance(picture.pixel(x, y)) - reference) > threshold


class Strip:
    def __init__(self, picture, output):
        self.picture, self.output, self.row = picture, output, row_of(output)
        self.reference = backdrop(picture, output, self.row)
        across = [(x, self.row) for x in range(output["x"], output["x"] + output["width"])]
        found = runs(picture, across, lambda colour: close_to(colour, ACTIVE, 8))
        self.active = [(output["x"] + start, length) for start, length in found]
        self.left = self.active[0][0] + self.active[0][1] if self.active else None
        self.right = self.active[1][0] if len(self.active) > 1 else None

    def tile_right(self):
        top = self.output["y"] + OVERVIEW["overview.screen.main.strip.y"] - 3
        height = scaled(OVERVIEW["overview.strip.thumb.height"], self.output) + 6
        width, gap = self.right - self.left, scaled(OVERVIEW["overview.strip.gap"], self.output)
        expected = self.left + DESKTOPS * (width + gap) + scaled(OVERVIEW["overview.strip.add.width"], self.output)
        for x in range(expected + TILE_SLACK, expected - TILE_SLACK, -1):
            if any(lit(self.picture, x, y, self.reference, BORDER_LIT) for y in range(top, top + height)):
                return x + 1
        return None


def make_desktops():
    vm.kwin_script(f"while (workspace.desktops.length < {DESKTOPS}) workspace.createDesktop(workspace.desktops.length, 'Desktop ' + (workspace.desktops.length + 1));"
                   "workspace.currentDesktop = workspace.desktops[0];", "ichor-desktops")


def middle_primary():
    found = sorted(vm.outputs(), key=lambda output: output["x"])
    vm.make_primary(found[len(found) // 2]["name"])
    return vm.outputs()


class Chrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        make_desktops()
        cls.original = next(o for o in vm.outputs() if o["primary"])["name"]
        cls.outputs = middle_primary()
        cls.main = next(o for o in cls.outputs if o["primary"])
        vm.pointer(cls.main["x"] + cls.main["width"] - 30, cls.main["y"] + cls.main["height"] - 30)
        cls.baseline = shot("baseline")
        cls.overview = open_overview(cls.baseline)
        cls.strips = {o["name"]: Strip(cls.overview, o) for o in cls.outputs}

    @classmethod
    def tearDownClass(cls):
        vm.invoke_shortcut("Overview")
        vm.make_primary(cls.original)

    def test_the_strip_is_on_every_monitor(self):
        for output in self.outputs:
            strip = self.strips[output["name"]]
            width, gap = scaled(OVERVIEW["overview.strip.thumb.width"], output), scaled(OVERVIEW["overview.strip.gap"], output)
            self.assertEqual([length for _, length in strip.active], [OVERVIEW["overview.strip.active.ring_width"]] * 2, output["name"])
            self.assertAlmostEqual(strip.right - strip.left, width, delta=1, msg=output["name"])
            for index in range(1, DESKTOPS):
                ring = strip.left + index * (width + gap) - 1
                self.assertTrue(lit(self.overview, ring, strip.row, strip.reference), f"{output['name']} thumbnail {index}")
                self.assertFalse(lit(self.overview, ring - 3, strip.row, strip.reference), f"{output['name']} thumbnail {index} outer edge")

    def test_the_strip_is_centred_and_spaced(self):
        for output in self.outputs:
            strip = self.strips[output["name"]]
            first = next(x for x in range(strip.right + OVERVIEW["overview.strip.active.ring_width"], output["x"] + output["width"])
                         if lit(self.overview, x, strip.row, strip.reference, RING_LIT))
            self.assertAlmostEqual(first + 1 - strip.right, scaled(OVERVIEW["overview.strip.gap"], output), delta=1, msg=output["name"])
            margins = (strip.left - output["x"], output["x"] + output["width"] - strip.tile_right())
            self.assertLessEqual(abs(margins[0] - margins[1]), 2, f"{output['name']}: {margins}")

    def test_the_add_tile_is_38_with_a_dashed_border(self):
        for output in self.outputs:
            strip = self.strips[output["name"]]
            right = strip.tile_right()
            size = scaled(OVERVIEW["overview.strip.add.width"], output)
            left = right - size
            self.assertAlmostEqual(left - (strip.left + DESKTOPS * (strip.right - strip.left) + DESKTOPS * scaled(OVERVIEW["overview.strip.gap"], output)), 0, delta=2)
            top = output["y"] + OVERVIEW["overview.screen.main.strip.y"]
            edge = [lit(self.overview, x, top, strip.reference) for x in range(left + 8, right - 8)]
            changes = sum(1 for before, after in zip(edge, edge[1:]) if before != after)
            self.assertGreaterEqual(changes, 2, f"{output['name']}: the top border is not dashed")
            self.assertFalse(lit(self.overview, right + 2, top + size // 2, strip.reference, BORDER_LIT))

    def test_search_is_only_on_the_main_monitor(self):
        for output in self.outputs:
            top = output["y"] + OVERVIEW["overview.screen.main.strip.y"] + OVERVIEW["overview.strip.thumb.height"] + SEARCH_GAP
            centre = output["x"] + output["width"] // 2
            changed = [(x, y) for y in range(top - 4, top + OVERVIEW["overview.search.height"] + 4) for x in range(centre - 160, centre + 160, 2)
                       if any(abs(a - b) > 4 for a, b in zip(channels_of(self.overview, x, y), chart_dimmed(self.baseline.mean(x, y, 1, 1))))]
            if output is not self.main:
                self.assertEqual(changed, [], output["name"])
                continue
            xs, ys = [x for x, _ in changed], [y for _, y in changed]
            self.assertAlmostEqual(max(xs) - min(xs) + 2, OVERVIEW["overview.search.width"], delta=3)
            self.assertAlmostEqual(max(ys) - min(ys) + 1, OVERVIEW["overview.search.height"], delta=1)
            self.assertAlmostEqual((max(xs) + min(xs)) / 2, centre, delta=2)
            self.assertAlmostEqual(min(ys), top, delta=1)

    def test_search_box_uses_the_chart_background(self):
        top = self.main["y"] + OVERVIEW["overview.screen.main.strip.y"] + OVERVIEW["overview.strip.thumb.height"] + SEARCH_GAP
        x, y = self.main["x"] + self.main["width"] // 2 - OVERVIEW["overview.search.width"] // 2 + SEARCH_PADDING // 2, top + OVERVIEW["overview.search.height"] // 2
        base = chart_dimmed(self.baseline.mean(x, y, 1, 1))
        want = [SEARCH_FILL_ALPHA * SEARCH_FILL[i] + (1 - SEARCH_FILL_ALPHA) * base[i] for i in range(3)]
        for channel, (expected, got) in enumerate(zip(want, channels_of(self.overview, x, y))):
            self.assertLessEqual(abs(expected - got), TOLERANCE, f"channel {channel}: want {expected:.1f}, got {got}")


def channels_of(picture, x, y):
    return [int(picture.pixel(x, y)[i:i + 2], 16) for i in (1, 3, 5)]


class Typing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        cls.original = next(o for o in vm.outputs() if o["primary"])["name"]
        cls.outputs = middle_primary()
        cls.main = next(o for o in cls.outputs if o["primary"])
        baseline = shot("baseline")
        spots = place_panes()
        title = PANES[-1][0]
        x, y = spots[title]
        cls.other = next(o for o in cls.outputs if o["x"] <= x < o["x"] + o["width"] and o["y"] <= y < o["y"] + o["height"])
        vm.kwin_script(f"for (const w of workspace.windowList()) if (w.caption === '{title}') workspace.activeWindow = w;", "ichor-activate")
        vm.pointer(cls.other["x"] + cls.other["width"] // 2, cls.other["y"] + cls.other["height"] // 2)
        open_overview(baseline)

    @classmethod
    def tearDownClass(cls):
        vm.invoke_shortcut("Overview")
        vm.in_session("pkill -f '[t]ests/vm/panes.py'")
        vm.make_primary(cls.original)

    def shown(self, picture, colour):
        return any(close_to(picture.pixel(x, y), colour, RING_TOLERANCE)
                   for o in self.outputs for y in range(o["y"] + 200, o["y"] + o["height"], 8) for x in range(o["x"], o["x"] + o["width"], 8))

    def test_typing_on_another_monitor_filters_every_screen(self):
        keep = PANES[3]
        vm.key("tap", *("minus" if character == "-" else character for character in keep[0].removeprefix("ichor-")))
        settle(lambda: not any(self.shown(shot("filtering"), colour) for title, colour in PANES if title != keep[0]), "the filter")
        picture = shot("filtered")
        self.assertTrue(self.shown(picture, keep[1]))
        top = self.main["y"] + OVERVIEW["overview.screen.main.strip.y"] + OVERVIEW["overview.strip.thumb.height"] + SEARCH_GAP
        field = (self.main["x"] + self.main["width"] // 2 - OVERVIEW["overview.search.width"] // 2, top, OVERVIEW["overview.search.width"], OVERVIEW["overview.search.height"])
        rows = range(field[1] + 4, field[1] + field[3] - 4)
        typed = [picture.pixel(x, y) for x in range(field[0] + 34, field[0] + 70) for y in rows]
        beyond = [picture.pixel(x, y) for x in range(field[0] + 100, field[0] + 150) for y in rows]
        self.assertTrue(any(close_to(colour, OVERVIEW["overview.token.ivory"], 40) for colour in typed))
        self.assertFalse(any(close_to(colour, OVERVIEW["overview.search.placeholder.color"], 6) for colour in beyond))
