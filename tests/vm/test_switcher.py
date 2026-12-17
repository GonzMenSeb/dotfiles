import colorsys
import contextlib
import json
import math
import re
import string
import unittest

from generate import switcher
from generate.chart import load_surface
from generate.look import channels as css_channels, css_shadow
from tests.vm import vm
from tests.vm.bench import first_install
from tests.vm.pictures import box_of, channels, close_to, luminance, runs, settle, shot

OUTPUTS = 3
TABBOX = "~/.local/share/kwin/tabbox"
KWIN_JOURNAL = "journalctl --user -b -t kwin_wayland --no-pager"
SWITCHER = load_surface("switcher")
GEOMETRY = load_surface("geometry")
THUMB_OUTLINE = css_shadow(SWITCHER["switcher.thumb.outline"])["spread"]
BACKDROP_ALPHA = 1 - SWITCHER["switcher.wallpaper.dim"]
RING = SWITCHER["switcher.card.selected.ring_color"]
THUMB = SWITCHER["switcher.thumb.background"]
BLOOD, BLOOD_ALPHA = css_channels(SWITCHER["switcher.card.selected.background"])
ABYSS = channels(GEOMETRY["geometry.wallpaper.backing_fill"])
PITCH = SWITCHER["switcher.card.width"] + SWITCHER["switcher.glass.gap"]
CHROME = SWITCHER["switcher.glass.padding"] + SWITCHER["switcher.glass.border_width"]
THUMB_WIDTH = SWITCHER["switcher.card.width"] - 2 * SWITCHER["switcher.card.padding"]
TOLERANCE = 4
SWATCH_TOLERANCE = 6
CORNER_REACHES = (12, 8, 4, 2)
RING_TOLERANCE = 24
BLOOD_TOLERANCE = 8
ICON_TOLERANCE = 2
DARK = 13
EDGE_SHARE = 0.6


def kwinrc(key):
    return vm.ssh(f"kreadconfig6 --file kwinrc --group TabBox --key {key}").stdout.strip()


@contextlib.contextmanager
def switcher_open():
    vm.key("down", "alt")
    vm.key("tap", "tab")
    try:
        yield
    finally:
        vm.key("up", "alt")


def open_and_close_switcher():
    with switcher_open():
        pass


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_layout_is_the_ichor_package_and_scope_follows_the_chart(self):
        self.assertEqual(kwinrc("LayoutName"), switcher.package_id())
        self.assertEqual([kwinrc(key) for key in ("DesktopMode", "MultiScreenMode", "ShowScreenMode")], ["1", "0", "0"])
        self.assertEqual(vm.ssh(f"ls {TABBOX} | grep -c '^ichor-'").stdout.strip(), "1")
        open_and_close_switcher()
        settle(lambda: vm.ssh("pgrep -x kwin_wayland", check=False).returncode == 0, "KWin after the switcher")
        journal = vm.in_session(KWIN_JOURNAL)
        self.assertNotIn("brokentabbox", journal)
        self.assertNotIn("Could not load window switcher package", journal)
        self.assertNotIn("Component failed to load", journal)


def swatch(index):
    red, green, blue = colorsys.hsv_to_rgb((70 + 22 * index) / 360, 0.55, 0.7)
    return "#%02x%02x%02x" % (round(red * 255), round(green * 255), round(blue * 255))


def pane_title(index):
    return f"ichor-pane-{string.ascii_lowercase[index]}"


def centre_of(output):
    return output["x"] + output["width"] // 2, output["y"] + output["height"] // 2


def start_panes(count):
    found = vm.outputs()
    primary = next(o for o in found if o["primary"])
    others = [o for o in found if not o["primary"]]
    spots = {}
    for index in range(count):
        output = primary if index < 3 else others[(index - 3) % len(others)]
        spots[pane_title(index)] = (output["x"] + 60 + 300 * (index % 3), output["y"] + 120 + 40 * (index // 3 % 3))
        vm.in_session(f"(nohup python3 ~/dotfiles/tests/vm/panes.py {pane_title(index)} '{swatch(index)}' "
                      f">/tmp/{pane_title(index)}.log 2>&1 &)")
    settle(lambda: all(vm.window_info(pane_title(index)) for index in range(count)), "the panes")
    vm.kwin_script(f"const spots = {json.dumps(spots)}; for (const w of workspace.windowList()) {{ const at = spots[w.caption]; "
                   "if (at) w.frameGeometry = {x: at[0], y: at[1], width: w.frameGeometry.width, height: w.frameGeometry.height}; "
                   f"if (w.caption == '{pane_title(0)}') workspace.activeWindow = w; }}", "ichor-panes")
    centre = centre_of(primary)
    vm.pointer(centre[0] - 1, centre[1])
    vm.pointer(*centre)


def stop_panes():
    vm.in_session("pkill -f '[t]ests/vm/panes.py'")
    settle(lambda: not vm.in_session("pgrep -f '[t]ests/vm/panes.py'"), "the panes closing")


def band(output):
    _, centre_y = centre_of(output)
    return output["x"], centre_y - 300, output["x"] + output["width"], centre_y + 300


def find_card(picture, output):
    card = None
    for reach in CORNER_REACHES:
        card = box_of(picture, band(output), RING, RING_TOLERANCE, reach=reach)
        if card and abs(card[2] - card[0] - SWITCHER["switcher.card.width"]) <= 2:
            break
    return card


def capture(output):
    found = {}

    def ready():
        found["picture"] = shot("switcher")
        found["card"] = find_card(found["picture"], output)
        return found["card"] is not None

    settle(ready, "the switcher")
    return found["picture"], found["card"]


def thumb_row(card):
    return card[1] + SWITCHER["switcher.card.padding"] + SWITCHER["switcher.thumb.height"] // 2


def thumb_starts(picture, output, row, count):
    colours = [swatch(index) for index in range(count)]
    points = [(x, row) for x in range(output["x"], output["x"] + output["width"])]
    return [output["x"] + start for start, _ in runs(picture, points, lambda pixel: any(close_to(pixel, c, SWATCH_TOLERANCE) for c in colours))]


class Grid(unittest.TestCase):
    COUNT = 5

    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        cls.output = next(o for o in vm.outputs() if o["primary"])
        cls.others = [o for o in vm.outputs() if not o["primary"]]
        start_panes(cls.COUNT)
        cls.baseline = shot("baseline")
        with switcher_open():
            cls.picture, cls.card = capture(cls.output)
            vm.pointer((cls.card[0] + cls.card[2]) // 2, (cls.card[1] + cls.card[3]) // 2)
            cls.hovered = shot("hovered")

    @classmethod
    def tearDownClass(cls):
        stop_panes()

    def test_cards_are_200_wide_16_apart_with_a_2px_inner_ring(self):
        left, top, right, bottom = self.card
        self.assertAlmostEqual(right - left, SWITCHER["switcher.card.width"], delta=1)
        row = thumb_row(self.card)
        edges = runs(self.picture, [(x, row) for x in range(left - 3, right + 3)], lambda pixel: close_to(pixel, RING, TOLERANCE))
        self.assertEqual(len(edges), 2)
        for _, width in edges:
            self.assertAlmostEqual(width, SWITCHER["switcher.card.selected.ring_width"], delta=1)
        starts = thumb_starts(self.picture, self.output, row, self.COUNT)
        self.assertEqual(len(starts), self.COUNT)
        for before, after in zip(starts, starts[1:]):
            self.assertAlmostEqual(after - before, PITCH, delta=1)

    def test_selected_card_is_blood_at_22_percent(self):
        left, top, _, _ = self.card
        row = thumb_row(self.card)
        starts = thumb_starts(self.picture, self.output, row, self.COUNT)
        other = next(start for start in starts if abs(start - (left + SWITCHER["switcher.card.padding"])) > PITCH // 2) - SWITCHER["switcher.card.padding"]
        inset = SWITCHER["switcher.card.padding"] // 2 + SWITCHER["switcher.card.selected.ring_width"]
        glass = channels(self.picture.pixel(other + inset, row))
        expected = [BLOOD_ALPHA * BLOOD[i] + (1 - BLOOD_ALPHA) * glass[i] for i in range(3)]
        measured = channels(self.picture.pixel(left + inset, row))
        for want, got in zip(expected, measured):
            self.assertAlmostEqual(got, want, delta=BLOOD_TOLERANCE)

    def test_thumb_box_is_130_with_a_radius_8_corner(self):
        left, top, _, bottom = self.card
        box_left = left + SWITCHER["switcher.card.padding"]
        column = box_left + THUMB_WIDTH // 2
        dark = lambda x, y: luminance(self.picture.pixel(x, y)) < DARK
        inside = lambda x, y: luminance(self.picture.pixel(x, y)) < EDGE_SHARE * luminance(self.picture.pixel(box_left - 4, y))
        first = next(y for y in range(top, bottom) if dark(column, y))
        last = next(y for y in range(bottom - 1, top, -1) if dark(column, y))
        self.assertAlmostEqual(last - first + 1, SWITCHER["switcher.thumb.height"] + 2 * THUMB_OUTLINE, delta=1.5)
        radius, outline = SWITCHER["switcher.thumb.radius"], THUMB_OUTLINE
        outer = radius + outline
        for depth in range(radius - 1):
            want = radius - math.sqrt(outer ** 2 - (outer - depth - 0.5) ** 2)
            got = next(x for x in range(box_left - outline, column) if inside(x, first + depth)) - box_left
            self.assertAlmostEqual(got, want, delta=1.5, msg=f"row {depth}")

    def test_label_icon_is_20_and_text_colours_follow_selection(self):
        left, top, _, _ = self.card
        row_top = top + SWITCHER["switcher.card.padding"] + SWITCHER["switcher.thumb.height"] + SWITCHER["switcher.label.margin_top"]
        icon_size = SWITCHER["switcher.label.icon.size"]
        text_left = SWITCHER["switcher.card.padding"] + icon_size + SWITCHER["switcher.label.gap"]
        starts = thumb_starts(self.picture, self.output, thumb_row(self.card), self.COUNT)
        rest_left = next(start for start in starts if abs(start - left - SWITCHER["switcher.card.padding"]) > PITCH // 2) - SWITCHER["switcher.card.padding"]
        for card_left, colour in ((left, SWITCHER["switcher.label.color.selected"]), (rest_left, SWITCHER["switcher.label.color.rest"])):
            pixels = [self.picture.pixel(x, y) for x in range(card_left + text_left, card_left + text_left + 60)
                      for y in range(row_top, row_top + icon_size)]
            self.assertTrue(close_to(max(pixels, key=luminance), colour, 12), colour)
        reference = lambda y: luminance(self.picture.pixel(left + SWITCHER["switcher.card.selected.ring_width"] + 1, y))
        rows = [y for y in range(row_top - 4, row_top + icon_size + 4)
                if any(abs(luminance(self.picture.pixel(left + SWITCHER["switcher.card.padding"] + dx, y)) - reference(y)) > 20 for dx in range(icon_size))]
        self.assertAlmostEqual(max(rows) - min(rows) + 1, icon_size, delta=ICON_TOLERANCE)

    def test_there_is_no_close_button(self):
        _, top, right, _ = self.card
        corner = [(x, y) for x in range(right - 30, right) for y in range(top + SWITCHER["switcher.card.selected.ring_width"], top + 30)]
        added = [point for point in corner if luminance(self.hovered.pixel(*point)) - luminance(self.picture.pixel(*point)) > 20]
        self.assertEqual(added, [])

    def test_backdrop_dims_the_active_monitor_only(self):
        dim = BACKDROP_ALPHA
        for output in [self.output, *self.others]:
            probes = [(output["x"] + 10, output["y"] + output["height"] - 30),
                      (output["x"] + output["width"] - 30, output["y"] + output["height"] - 30)]
            for point in probes:
                was = channels(self.baseline.pixel(*point))
                now = channels(self.picture.pixel(*point))
                want = [(1 - dim) * was[i] + dim * ABYSS[i] for i in range(3)] if output is self.output else was
                for expected, got in zip(want, now):
                    self.assertAlmostEqual(got, expected, delta=TOLERANCE, msg=f"{output['name']} {point}")


class SingleWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        cls.output = next(o for o in vm.outputs() if o["primary"])
        start_panes(1)

    @classmethod
    def tearDownClass(cls):
        stop_panes()

    def test_a_single_window_still_centres_the_card(self):
        with switcher_open():
            _, card = capture(self.output)
        want_x, want_y = centre_of(self.output)
        self.assertAlmostEqual((card[0] + card[2]) / 2, want_x, delta=2)
        self.assertAlmostEqual((card[1] + card[3]) / 2, want_y, delta=2)


class ManyWindows(unittest.TestCase):
    COUNT = 10

    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)
        cls.output = next(o for o in vm.outputs() if o["primary"])
        start_panes(cls.COUNT)

    @classmethod
    def tearDownClass(cls):
        stop_panes()

    def test_many_windows_wrap_inside_ninety_percent(self):
        with switcher_open():
            picture, card = capture(self.output)
        row = thumb_row(card)
        starts = thumb_starts(picture, self.output, row, self.COUNT)
        glass = starts[-1] + THUMB_WIDTH + SWITCHER["switcher.card.padding"] - (starts[0] - SWITCHER["switcher.card.padding"]) + 2 * CHROME
        self.assertLessEqual(glass, self.output["width"] * switcher.MAX_WIDTH_SHARE)
        column = card[0] + SWITCHER["switcher.card.padding"] + THUMB_WIDTH // 2
        rows = runs(picture, [(column, y) for y in range(band(self.output)[1], band(self.output)[3])],
                    lambda pixel: any(close_to(pixel, swatch(index), SWATCH_TOLERANCE) for index in range(self.COUNT)))
        self.assertEqual(len(rows), 2)


class WrapUp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_no_cores_and_no_qml_errors(self):
        cores = vm.ssh('sudo coredumpctl list --no-legend --no-pager --since "$(uptime -s)" 2>/dev/null', check=False).stdout
        self.assertNotIn("kwin_wayland", cores)
        ours = re.compile(rf"ichor[_./]overview|{re.escape(switcher.package_id())}")
        faulty = [line for line in vm.in_session("journalctl --user -b -o cat --no-pager").splitlines()
                  if ours.search(line) and "Error" in line]
        self.assertEqual(faulty, [])


if __name__ == "__main__":
    unittest.main()
