import re
import time
import unittest

from generate import ghostty as chart
from generate.chart import load_surface
from tests.vm import ghostty as window, vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.ghostty import ansi, blend, clusters, near, spec
from tests.vm.limits import platform_limit
from tests.vm.pictures import close_to, luminance, runs, settle, shot

GH_CHROME = load_surface("gh-chrome")
CONFIG = "~/.config/ghostty/config.ghostty"
SHORTCUTS = {
    "new-tab": "new_tab",
    "split-right": "new_split:right",
    "split-down": "new_split:down",
    "zoom-pane": "toggle_split_zoom",
    "tab-overview": "toggle_tab_overview",
}


def shown_config():
    return vm.ssh("ghostty +show-config").stdout


def shown(key, text):
    return re.findall(rf"^{re.escape(key)} = (.*)$", text, re.MULTILINE)


def printed(value):
    return str(value).lower() if isinstance(value, bool) else str(value)


class Install(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_ghostty_is_the_pinned_build(self):
        self.assertEqual(vm.ssh("rpm -q ghostty").stdout.strip(), "ghostty-1.4.0-2.fc45.x86_64")
        self.assertRegex(vm.ssh("rpm -q gtk4-layer-shell").stdout.strip(), r"\.fc45\.")
        repo = vm.ssh("dnf5 repoquery --installed --qf '%{from_repo}\\n' gtk4-layer-shell").stdout.strip()
        self.assertNotIn("ichor-local", repo)

    def test_config_validates(self):
        result = vm.ssh("ghostty +validate-config 2>&1", check=False)
        self.assertEqual(result.stdout.strip(), "")

    def test_shown_config_is_ichors(self):
        text = shown_config()
        self.assertEqual(shown("window-theme", text), ["ghostty"])
        self.assertEqual(shown("bold-color", text), [chart.bold_colour()])
        self.assertEqual(shown("quick-terminal-size", text), [f"{GH_CHROME['gh-chrome.setting.quick-terminal-size']}%"])

    def test_every_chart_setting_is_what_ghostty_loads(self):
        text = shown_config()
        for name in ("theme", "font-size", "adjust-cell-height", "background-opacity", "background-blur", "window-padding-x",
                     "window-padding-y", "window-padding-balance", "cursor-style-blink", "window-decoration", "gtk-toolbar-style",
                     "gtk-wide-tabs", "unfocused-split-opacity"):
            with self.subTest(setting=name):
                self.assertEqual(shown(name, text), [printed(GH_CHROME[f"gh-chrome.setting.{name}"])])
        self.assertEqual(shown("font-family", text)[-1], GH_CHROME["gh-chrome.setting.font-family"])
        self.assertEqual(shown("window-titlebar-background", text), [GH_CHROME["gh-chrome.setting.window-titlebar-background.crypt"]])
        self.assertEqual(shown("split-divider-color", text), [GH_CHROME["gh-chrome.setting.split-divider-color.seam"]])
        self.assertTrue(shown("gtk-custom-css", text)[0].endswith("/" + GH_CHROME["gh-chrome.setting.gtk-custom-css"]))
        self.assertTrue(GH_CHROME["gh-chrome.setting.bold-is-bright"])
        self.assertEqual(shown("bold-color", text), [chart.bold_colour()])

    def test_ichor_wins_over_the_users_own_keys(self):
        vm.ssh(f"cp {CONFIG} /tmp/ichor-config.saved")
        try:
            vm.ssh(f"{{ printf 'font-family = DejaVu Sans Mono\\nbackground = #ffffff\\nfont-size = 14\\n'; cat /tmp/ichor-config.saved; }} > {CONFIG}")
            text = shown_config()
        finally:
            vm.ssh(f"cp /tmp/ichor-config.saved {CONFIG}")
        self.assertEqual(shown("font-family", text)[0], GH_CHROME["gh-chrome.setting.font-family"])
        self.assertEqual(shown("background", text), [GH_CHROME["gh-chrome.chrome.win.background.void"]])
        self.assertEqual(shown("font-size", text), [str(GH_CHROME["gh-chrome.setting.font-size"])])

    def test_chart_shortcuts_are_ghostty_defaults(self):
        keybinds = vm.ssh("ghostty +list-keybinds --plain").stdout
        for name, action in SHORTCUTS.items():
            trigger = chart.keybind_trigger(chart.spec()[f"gh-splits.shortcut.{name}"])
            self.assertIn(f"{trigger}={action}", keybinds.replace(" ", ""), name)

    def test_kdeglobals_makes_ghostty_the_desktop_terminal(self):
        def read(key):
            return vm.ssh(f"kreadconfig6 --file kdeglobals --group General --key {key}").stdout.strip()

        self.assertEqual(read("TerminalService"), chart.TERMINAL_SERVICE)
        self.assertEqual(read("TerminalApplication"), chart.TERMINAL_EXEC)
        entry = vm.ssh(f"grep -x 'Exec=.*' /usr/share/applications/{chart.TERMINAL_SERVICE}").stdout.splitlines()[0]
        self.assertEqual(entry, f"Exec={chart.TERMINAL_EXEC}")

    def test_ctrl_alt_t_is_bound_to_ghostty_and_not_to_konsole(self):
        self.assertIn(f"X-KDE-Shortcuts={chart.TERMINAL_SHORTCUT}",
                      vm.ssh(f"cat /usr/share/applications/{chart.TERMINAL_SERVICE}").stdout.splitlines())
        stored = vm.ssh(f"kreadconfig6 --file kglobalshortcutsrc --group services --group {chart.KONSOLE_SERVICE} --key _launch").stdout.strip()
        self.assertEqual(stored, "none")
        code = chart.terminal_code()
        self.assertIn(code, window.launch_codes(chart.TERMINAL_SERVICE))
        self.assertNotIn(code, window.launch_codes(chart.KONSOLE_SERVICE))

    def test_second_install_changes_nothing(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        self.assertIn("ichor: system changed=0", again)
        self.assertIn("ichor: session changed=0", again)


CAPTION = "ic1"
TABS = 4
TEXT_FREE_ROW = 26
EDGE_ROW = 16
OFF_GLYPH = 4
LAST_ROW_FRACTION = 2 / 3


def setUpModule():
    first_install()


def session_size():
    ffterm = load_surface("ffterm")
    return ffterm["ffterm.session.window.width"], ffterm["ffterm.session.window.height"]


def header_inset(side):
    return window.pixels(spec("gc.header.padding").split()[side])


def at(picture, frame, dx, dy):
    return picture.pixel(frame["x"] + dx, frame["y"] + dy)


def ring_edges(picture, frame, row):
    size, gap = spec("gc.buttons.ring.size"), spec("gc.buttons.gap")
    right = frame["x"] + frame["width"] - 1
    reach = header_inset(1) + 3 * size + 2 * gap
    background, ring = luminance(spec("gc.header.background.crypt")), luminance(spec("gc.buttons.ring.color.fog"))
    points = [(x, row) for x in range(right - reach - 2, right + 1)]
    inked = runs(picture, points, lambda colour: luminance(colour) >= (background + ring) / 2)
    edges = [(points[start][0], points[start + length - 1][0]) for start, length in inked]
    return [(edges[i][0], edges[i + 1][1]) for i in range(0, len(edges) - 1, 2)], len(edges)


def inked(colour, base, stroke):
    return luminance(colour) >= luminance(base) + 0.3 * (luminance(stroke) - luminance(base))


def title_pixels(picture, frame, minimum):
    inset = window.pixels(spec("gc.title.padding").split()[1])
    crypt = luminance(spec("gc.header.background.crypt"))
    return [(x, y, picture.pixel(x, y))
            for x in range(frame["x"] + inset, frame["x"] + frame["width"] - inset)
            for y in range(frame["y"], frame["y"] + spec("gc.header.height"))
            if luminance(picture.pixel(x, y)) - crypt > minimum]


def active_span(picture, frame):
    padding = window.pixels(spec("gc.tabbar.padding").split()[1])
    row = frame["y"] + spec("gc.header.height") + TEXT_FREE_ROW
    points = [(x, row) for x in range(frame["x"] + padding, frame["x"] + frame["width"] - padding)]
    found = runs(picture, points, lambda colour: close_to(colour, spec("gc.tab.active.background.void"), 2))
    start, length = max(found, key=lambda run: run[1])
    return points[start][0], points[start + length - 1][0]


class Chrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(CAPTION, session_size(), tabs=TABS)
        cls.top = cls.frame["y"]
        cls.bar = cls.top + spec("gc.header.height")
        cls.row = cls.top + spec("gc.header.height") // 2
        vm.pointer(*window.park(cls.frame))
        cls.focused = shot("focused")
        right = cls.frame["x"] + cls.frame["width"] - 1 - header_inset(1)
        vm.pointer(right - spec("gc.buttons.ring.size") // 2, cls.row)
        time.sleep(0.7)
        cls.hover = shot("hover")
        vm.pointer(*window.park(cls.frame))
        window.defocus()
        time.sleep(1)
        cls.unfocused = shot("unfocused")

    def test_header_is_34_crypt(self):
        crypt = GH_CHROME["gh-chrome.header.surface"]
        for dy in range(GH_CHROME["gh-chrome.header.height"]):
            colour = at(self.focused, self.frame, 200, dy)
            self.assertTrue(close_to(colour, crypt, 2), f"row {dy}: {colour}")

    def test_tab_bar_is_32_on_the_same_crypt_with_an_ash_bottom_line(self):
        crypt, header = GH_CHROME["gh-chrome.tabbar.surface"], GH_CHROME["gh-chrome.header.height"]
        last = GH_CHROME["gh-chrome.tabbar.height"] - 1
        clear = self.frame["width"] - spec("gc.tab.max-width")
        for dy in range(header, header + last):
            colour = at(self.focused, self.frame, clear, dy)
            self.assertTrue(close_to(colour, crypt, 2), f"row {dy}: {colour}")
        line = re.search(r"#[0-9a-f]{6}", spec("gc.tabbar.bottom-line")).group(0)
        colour = at(self.focused, self.frame, clear, header + last)
        self.assertTrue(close_to(colour, line, 2), colour)

    def test_title_is_bone_centred(self):
        found = title_pixels(self.focused, self.frame, 40)
        self.assertTrue(found, "no title pixels between the button groups")
        columns = [x for x, _, _ in found]
        centre = (min(columns) + max(columns)) / 2
        self.assertAlmostEqual(centre, self.frame["x"] + (self.frame["width"] - 1) / 2, delta=2)
        brightest = max((colour for _, _, colour in found), key=luminance)
        self.assertTrue(close_to(brightest, spec("gc.title.color.bone"), 6), brightest)

    def test_three_rings_14_px_9_apart_fog(self):
        rings, edges = ring_edges(self.focused, self.frame, self.row)
        self.assertEqual(edges, 2 * GH_CHROME["gh-chrome.header.buttons.count"], rings)
        for left, right in rings:
            self.assertAlmostEqual(right - left + 1, spec("gc.buttons.ring.size"), delta=1, msg=rings)
        for (_, previous), (following, _) in zip(rings, rings[1:]):
            self.assertAlmostEqual(following - previous - 1, spec("gc.buttons.gap"), delta=1, msg=rings)
        self.assertAlmostEqual(self.frame["x"] + self.frame["width"] - 1 - rings[-1][1], header_inset(1), delta=1, msg=rings)

    def test_header_buttons_show_the_chart_glyphs(self):
        button = (self.frame["x"] + header_inset(3), self.top + (spec("gc.header.height") - spec("gc.newtab-button.height")) // 2)
        height = spec("gc.newtab-button.height")
        plus = [(x, y) for x in range(button[0], button[0] + 22) for y in range(button[1], button[1] + height)
                if inked(self.focused.pixel(x, y), spec("gc.header.background.crypt"), spec("gc.newtab-button.plus.stroke"))]
        self.assertGreaterEqual(len(plus), 10, "the plus glyph is missing")
        arrow_size = spec("gc.newtab-button.arrow.size")
        arrow = [(x, y) for x in range(button[0] + spec("gc.newtab-button.arrow.x"), button[0] + spec("gc.newtab-button.arrow.x") + arrow_size)
                 for y in range(self.row - arrow_size // 2, self.row - arrow_size // 2 + arrow_size)
                 if inked(self.focused.pixel(x, y), spec("gc.header.background.crypt"), spec("gc.newtab-button.arrow.stroke"))]
        self.assertGreaterEqual(len(arrow), 4, "the arrow glyph is missing")
        rings, _ = ring_edges(self.focused, self.frame, self.row)
        zone = self.frame["x"] + self.frame["width"] - window.pixels(spec("gc.title.padding").split()[1])
        right_hand = [(x, y) for x in range(zone, rings[0][0] - 2) for y in range(self.top, self.top + spec("gc.header.height"))
                      if inked(self.focused.pixel(x, y), spec("gc.header.background.crypt"), spec("gc.right-buttons.overview.stroke"))]
        groups = clusters({x for x, _ in right_hand}, 4)
        self.assertEqual(len(groups), 2, groups)
        for group in groups:
            self.assertGreaterEqual(len([1 for x, _ in right_hand if group[0] <= x <= group[-1]]), 10, group)

    def test_active_tab_is_void_with_an_inset_arterial_line(self):
        left, right = active_span(self.focused, self.frame)
        void, art = spec("gc.tab.active.background.void"), spec("gc.tab.active.line.color.art")
        fill = self.focused.pixel(left + 60, self.bar + 10)
        self.assertTrue(close_to(fill, void, 2), fill)
        for row in range(self.bar, self.bar + GH_CHROME["gh-chrome.tabbar.active-line.height"]):
            points = [(x, row) for x in range(left, right + 1)]
            inked = runs(self.focused, points, lambda colour: close_to(colour, art, 4))
            self.assertTrue(inked, f"no arterial line on row {row}")
            first, last = points[inked[0][0]][0], points[inked[-1][0] + inked[-1][1] - 1][0]
            self.assertAlmostEqual(first, left + spec("gc.tab.active.line.left"), delta=1)
            self.assertAlmostEqual(last, right - spec("gc.tab.active.line.right"), delta=1)
            for outside in (left + 2, right - 2):
                self.assertFalse(close_to(self.focused.pixel(outside, row), art, 8), f"art at {outside}, row {row}")

    @platform_limit("libadwaita gives every tab an equal share of the tab bar up to 220 px and never sizes one by its title")
    def test_tabs_take_their_natural_width_from_120(self):
        minimum = spec("gc.tab.min-width")
        start = self.frame["x"] + window.pixels(spec("gc.tabbar.padding").split()[1])
        active_left, active_right = active_span(self.focused, self.frame)
        row = self.bar + EDGE_ROW
        edges = [start]
        for index in range(1, TABS - 1):
            expected = start + index * minimum
            seams = [x for x in range(expected - 6, expected + 7) if close_to(self.focused.pixel(x, row), spec("gc.tab.separator.color.seam"), 6)]
            found = clusters(seams, 2)
            self.assertEqual(len(found), 1, f"separator {index}: {found}")
            edges.append(sum(found[0]) / len(found[0]))
        edges.append(active_left)
        widths = [b - a for a, b in zip(edges, edges[1:])] + [active_right - active_left + 1]
        self.assertEqual(len(widths), TABS, widths)
        for width in widths:
            self.assertAlmostEqual(width, minimum, delta=1, msg=widths)

    def test_unfocused_window_goes_grey(self):
        found = title_pixels(self.unfocused, self.frame, 20)
        self.assertTrue(found, "no title pixels when unfocused")
        brightest = max((colour for _, _, colour in found), key=luminance)
        self.assertTrue(close_to(brightest, spec("gc.title.unfocused.color.mute"), 6), brightest)
        rings, _ = ring_edges(self.focused, self.frame, self.row)
        seam = spec("gc.buttons.unfocused.ring.seam")
        self.assertTrue(any(close_to(self.unfocused.pixel(rings[0][0] + d, self.row), seam, 2) for d in (0, 1)),
                        [self.unfocused.pixel(rings[0][0] + d, self.row) for d in (0, 1)])
        left, _ = active_span(self.focused, self.frame)
        line = self.unfocused.pixel(left + spec("gc.tab.active.line.left") + 10, self.bar)
        self.assertTrue(close_to(line, spec("gc.tab.unfocused.active-line.mute"), 2), line)

    def test_hover_fills_the_close_ring_blood(self):
        rings, _ = ring_edges(self.focused, self.frame, self.row)
        left, right = rings[-1]
        centre = (left + right) // 2
        blood = spec("gc.buttons.close-hover.background.blood")
        for dy in (-OFF_GLYPH, OFF_GLYPH):
            colour = self.hover.pixel(centre, self.row + dy)
            self.assertTrue(close_to(colour, blood, 2), f"{dy}: {colour}")
        inner = [self.hover.pixel(x, y) for x in range(centre - 4, centre + 5) for y in range(self.row - 4, self.row + 5)]
        self.assertTrue(inked(max(inner, key=luminance), blood, spec("gc.buttons.hover.glyph.ivory")), max(inner, key=luminance))


class Cells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.ffterm = load_surface("ffterm")
        vm.ssh(f"rm -f {window.GO_FILE} {window.SIZE_FILE}")
        cls.frame = window.open_window(CAPTION, session_size(), tabs=TABS, command=window.fixture_command())
        vm.ssh(f"touch {window.GO_FILE}")
        settle(lambda: vm.ssh(f"test -s {window.SIZE_FILE}", check=False).returncode == 0, "the fixture's size report")
        time.sleep(window.RENDER_SETTLE)
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("cells")
        cls.backdrop = window.backdrop_grey(cls.picture, cls.frame)
        cls.origin = window.grid_origin(cls.picture, cls.frame, TABS)
        cls.cell = (cls.ffterm["ffterm.session.cell.width"], cls.ffterm["ffterm.session.cell.height"])

    def cell_at(self, column, row):
        return self.origin[0] + column * self.cell[0], self.origin[1] + row * self.cell[1]

    def test_cells_are_8_by_20(self):
        x, y = self.origin
        white = ansi(15)
        across = window.measure_run(self.picture, x, y + self.cell[1] // 2, 1, 0, white, 2)
        down = window.measure_run(self.picture, x + self.cell[0] // 2, y, 0, 1, white, 2)
        self.assertEqual((across, down), (window.WHITE_RUN * self.cell[0], self.cell[1]))

    def test_grid_is_156_by_36(self):
        size = vm.ssh(f"cat {window.SIZE_FILE}").stdout.split()
        self.assertEqual(size, [str(self.ffterm["ffterm.session.grid.rows"]), str(self.ffterm["ffterm.session.grid.cols"])])

    def test_padding_balances_about_14_and_12(self):
        left, top = window.content_origin(self.frame, TABS)
        cols, rows = self.ffterm["ffterm.session.grid.cols"], self.ffterm["ffterm.session.grid.rows"]
        paddings = {
            "left": self.origin[0] - left,
            "right": left + self.frame["width"] - (self.origin[0] + cols * self.cell[0]),
            "top": self.origin[1] - top,
            "bottom": self.frame["y"] + self.frame["height"] - (self.origin[1] + rows * self.cell[1]),
        }
        wanted_x = self.ffterm["ffterm.session.term.padding"]
        wanted_y = window.pixels(spec("gc.term.padding").split()[0])
        self.assertLessEqual(abs(paddings["left"] - paddings["right"]), 1, paddings)
        self.assertLessEqual(abs(paddings["top"] - paddings["bottom"]), 1, paddings)
        for side in ("left", "right"):
            self.assertTrue(wanted_x <= paddings[side] < wanted_x + self.cell[0], paddings)
        for side in ("top", "bottom"):
            self.assertTrue(wanted_y <= paddings[side] < wanted_y + self.cell[1], paddings)

    def test_ansi_rows_use_the_ichor_palette(self):
        for number in range(8):
            x, y = self.cell_at(0, window.ANSI_ROW + number)
            colour = self.picture.pixel(x + self.cell[0] // 2, y + self.cell[1] // 2)
            self.assertTrue(close_to(colour, ansi(number), 2), f"ansi {number}: {colour}")

    def test_bold_red_is_bright_red(self):
        x, y = self.cell_at(0, window.BOLD_ROW)
        glyph = [self.picture.pixel(x + dx, y + dy) for dx in range(self.cell[0]) for dy in range(self.cell[1])]
        brightest = max(glyph, key=luminance)
        self.assertTrue(close_to(brightest, ansi(9), 8), brightest)

    def test_cursor_is_an_arterial_block(self):
        x, y = self.cell_at(0, window.CURSOR_ROW)
        art = spec("gc.cursor.background.art")
        cell = [self.picture.pixel(x + dx, y + dy) for dx in range(self.cell[0]) for dy in range(self.cell[1])]
        share = sum(close_to(colour, art, 2) for colour in cell) / len(cell)
        self.assertGreaterEqual(share, 0.8, share)

    def test_background_is_void_at_94(self):
        x, y = self.cell_at(60, 20)
        seen = self.picture.mean(x, y, 2 * self.cell[0], self.cell[1])
        want = blend(GH_CHROME["gh-chrome.chrome.win.background.void"], GH_CHROME["gh-chrome.setting.background-opacity"], self.backdrop)
        self.assertTrue(near(seen, want, 3), f"{seen} against {want}")


class Frame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(CAPTION, session_size())
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("frame")
        cls.backdrop = window.backdrop_grey(cls.picture, cls.frame)

    def test_corners_are_10(self):
        radius = spec("gc.win.radius")
        inside = spec("gc.header.background.crypt")
        for side in ("left", "right"):
            fitted = window.corner_radius(self.picture, self.frame, self.backdrop, inside, side)
            self.assertAlmostEqual(fitted, radius, delta=2, msg=side)

    def test_shadow_follows_the_chart_css(self):
        css, radius = spec("gc.win.shadow"), spec("gc.win.radius")
        width, height = self.frame["width"], self.frame["height"]
        points = [(width // 2, height + d) for d in (4, 16, 32, 48)] + [(-d, height // 2) for d in (4, 16, 32)]
        for x, y in points:
            seen = 1 - luminance(at(self.picture, self.frame, x, y)) / window.brightness(self.backdrop)
            want = window.shadow_alpha(css, (0, 0, width, height), radius, x, y)
            self.assertAlmostEqual(seen, want, delta=0.03, msg=f"at {(x, y)} from the window's corner")


class Blur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        size = session_size()
        cls.split = window.ORIGIN[0] + size[0] * 3 // 4
        window.stage(cls.split)
        cls.frame = window.open_window(CAPTION, size)
        vm.pointer(*window.park(cls.frame))
        cls.row = cls.frame["y"] + int(cls.frame["height"] * LAST_ROW_FRACTION)
        cls.edge = shot("blur-edge")
        window.start_backdrop(window.BACKDROP_STRIPES)
        cls.stripes = shot("blur-stripes")

    def test_backdrop_edge_is_blurred_behind_the_terminal(self):
        row = [luminance(self.edge.pixel(x, self.row)) for x in range(self.split - 40, self.split + 40)]
        low, high = min(row), max(row)
        self.assertGreaterEqual(high - low, 8, "the white half does not show through the terminal")
        ramp = [value for value in row if low + 0.1 * (high - low) < value < high - 0.1 * (high - low)]
        self.assertGreater(len(ramp), 4, row)

    def test_blur_band_is_measured(self):
        margin = window.shadow_margin(spec("gc.win.shadow"))
        values = [luminance(self.stripes.pixel(x, self.row)) for x in range(self.frame["x"] + 1, self.frame["x"] + 1 + margin + 40)]
        band = window.band_width(values)
        print(f"ghostty blur band: {band}px against a {margin}px CSD margin")
        self.assertLessEqual(band, margin)


if __name__ == "__main__":
    unittest.main()
