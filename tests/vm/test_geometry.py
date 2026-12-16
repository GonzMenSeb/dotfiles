import json
import math
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from generate.chart import load_surface
from tests.vm import vm
from tests.vm.bench import first_install

GALLERY = "ichor-gallery"
CLIENT = (800, 600)
PLACE = (300, 200)
POINTER = (PLACE[0] + 600, PLACE[1] + 450)


def for_gallery(body):
    return f'for (const w of workspace.windowList()) {{ if (w.caption === "{GALLERY}") {{ {body} }} }}'


PLACE_WINDOW = for_gallery(f"w.frameGeometry = {{x: {PLACE[0]}, y: {PLACE[1]}, width: w.frameGeometry.width, "
                           "height: w.frameGeometry.height}; workspace.activeWindow = w;")
TOGGLE_MINIMIZED = for_gallery("w.minimized = !w.minimized;")
ACTIVATE_DESKTOP = "for (const w of workspace.windowList()) { if (w.desktopWindow) { workspace.activeWindow = w; break; } }"


class Picture:
    def __init__(self, path):
        data = subprocess.run(["convert", str(path), "ppm:-"], capture_output=True, check=True).stdout
        _, width, _, _, self.pixels = data.split(maxsplit=4)
        self.width = int(width)

    def pixel(self, x, y):
        offset = 3 * (y * self.width + x)
        return "#" + self.pixels[offset:offset + 3].hex()

    def mean(self, x, y, width, height):
        pixels = [channels(self.pixel(x + dx, y + dy)) for dx in range(width) for dy in range(height)]
        return [sum(p[i] for p in pixels) / len(pixels) for i in range(3)]


def channels(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(colour):
    return sum(channels(colour)) / 3


def close_to(a, b, tolerance):
    return all(abs(x - y) <= tolerance for x, y in zip(channels(a), channels(b)))


def css_shadow(text):
    numbers = [int(n.removesuffix("px")) for n in text.split("rgba")[0].split()]
    alpha = float(text.split("rgba(")[1].rstrip(")").split(",")[3])
    return {"y": numbers[1], "blur": numbers[2], "spread": numbers[3], "alpha": alpha}


def css_alpha(shadow, size, point):
    sigma = shadow["blur"] / 2
    cdf = lambda value: 0.5 * (1 + math.erf(value / (sigma * math.sqrt(2))))
    spread, (width, height), (x, y) = shadow["spread"], size, point
    across = cdf(width + spread - x) - cdf(-spread - x)
    down = cdf(height + shadow["y"] + spread - y) - cdf(shadow["y"] - spread - y)
    return shadow["alpha"] * across * down


def shot(name):
    path = Path(tempfile.mkdtemp()) / f"{name}.png"
    vm.shot(path)
    return Picture(path)


def settle(predicate, what):
    if not vm.wait_until(predicate, 30):
        raise RuntimeError(f"{what} did not happen within 30 s")


def command(name):
    global sequence
    sequence += 1
    vm.ssh(f"echo '{sequence} {name}' > /tmp/ichor-gallery.cmd")
    report = {}

    def answered():
        nonlocal report
        text = vm.ssh("cat /tmp/ichor-gallery.json 2>/dev/null", check=False).stdout
        report = json.loads(text) if text.strip() else {}
        return report.get("seq") == str(sequence)

    settle(answered, f"the gallery's answer to {name}")
    time.sleep(0.5)
    return report


sequence = 0


def setUpModule():
    first_install()
    vm.ssh("rpm -q python3-pyqt6 >/dev/null || sudo dnf install -y -q python3-pyqt6")
    vm.in_session("(nohup python3 ~/dotfiles/tests/vm/gallery.py >/tmp/gallery.log 2>&1 &)")
    settle(lambda: vm.window_info(GALLERY), "the gallery window")


def tearDownModule():
    vm.in_session("pkill -f '[t]ests/vm/gallery.py'")


def place_and_activate():
    vm.kwin_script(PLACE_WINDOW, "ichor-place")
    vm.move_pointer(*POINTER)
    time.sleep(0.5)


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        place_and_activate()
        cls.menu = command("menu")
        cls.frame = vm.window_info(GALLERY)
        cls.active = shot("active")
        vm.kwin_script(ACTIVATE_DESKTOP, "ichor-desktop")
        time.sleep(1)
        cls.inactive = shot("inactive")
        vm.kwin_script(TOGGLE_MINIMIZED, "ichor-minimize")
        time.sleep(2)
        cls.bare = shot("bare")
        vm.kwin_script(TOGGLE_MINIMIZED, "ichor-minimize")
        cls.windows = load_surface("windows")
        cls.menus = load_surface("menus")
        cls.size = (int(cls.frame["width"]), int(cls.frame["height"]))

    def test_window_is_where_it_was_placed(self):
        self.assertEqual((self.frame["x"], self.frame["y"]), PLACE)

    def test_title_bar_is_the_chart_height(self):
        self.assertEqual(self.size, (CLIENT[0], CLIENT[1] + self.windows["windows.titlebar.height"]))

    def test_title_bar_is_crypt(self):
        colour = self.active.pixel(PLACE[0] + 120, PLACE[1] + 6)
        self.assertTrue(close_to(colour, self.windows["windows.titlebar.background"], 2), colour)

    def test_buttons_are_rings_of_the_chart_size_gap_and_inset(self):
        y = PLACE[1] + self.windows["windows.titlebar.height"] // 2
        right = PLACE[0] + CLIENT[0] - 1
        background = luminance(self.windows["windows.titlebar.background"])
        ring = luminance(self.windows["windows.buttons.rest.ring_color"])
        inked = [x for x in range(right - 80, right + 1) if luminance(self.active.pixel(x, y)) >= (background + ring) / 2]
        runs = [[x] for x in inked[:1]]
        for x in inked[1:]:
            runs[-1].append(x) if x == runs[-1][-1] + 1 else runs.append([x])
        self.assertEqual(len(runs), 6, runs)
        rings = [(runs[i][0], runs[i + 1][-1]) for i in range(0, 6, 2)]
        for left, far in rings:
            self.assertEqual(far - left + 1, self.windows["windows.buttons.diameter"], rings)
        for (_, previous), (following, _) in zip(rings, rings[1:]):
            self.assertEqual(following - previous - 1, self.windows["windows.buttons.gap"], rings)
        self.assertEqual(right - rings[-1][1], int(self.windows["windows.titlebar.padding"].split()[1].removesuffix("px")))

    def assert_shadow(self, picture, css, points):
        shadow = css_shadow(css)
        for x, y in points:
            seen = 1 - luminance(picture.pixel(PLACE[0] + x, PLACE[1] + y)) / luminance(self.bare.pixel(PLACE[0] + x, PLACE[1] + y))
            self.assertAlmostEqual(seen, css_alpha(shadow, self.size, (x, y)), delta=0.03, msg=f"at {(x, y)} from the window's corner")

    def test_active_shadow_follows_the_chart_css(self):
        width, height = self.size
        below = [(width // 2, height + d) for d in (4, 16, 28, 48)]
        beside = [(-d, height // 2) for d in (4, 16, 32)]
        self.assert_shadow(self.active, self.windows["windows.frame.shadow.active"], below + beside)

    def test_inactive_shadow_follows_the_chart_css(self):
        width, height = self.size
        below = [(width // 2, height + d) for d in (4, 12, 24)]
        beside = [(-d, height // 2) for d in (4, 12)]
        self.assert_shadow(self.inactive, self.windows["windows.frame.shadow.inactive"], below + beside)

    def test_title_text_is_bone_when_active_and_mute_when_inactive(self):
        for picture, state in ((self.active, "active"), (self.inactive, "inactive")):
            text = [picture.pixel(x, y) for x in range(PLACE[0] + 300, PLACE[0] + 500) for y in range(PLACE[1] + 8, PLACE[1] + 26)]
            brightest = max(text, key=luminance)
            self.assertTrue(close_to(brightest, self.windows[f"windows.title.color.{state}"], 12), f"{state}: {brightest}")

    def test_window_corners_are_circles_of_the_chart_radius_without_outlines(self):
        radius = self.windows["windows.frame.corner_radius"]
        right, bottom = PLACE[0] + CLIENT[0] - 1, PLACE[1] + self.size[1] - 1
        swatch = channels(self.menu["swatch"])
        level = lambda dx, dy: luminance(self.active.pixel(right - dx, bottom - dy))
        self.assertTrue(all(near(channels(self.active.pixel(right, bottom - dy)), swatch, 4) for dy in range(30, 60)), "an outline runs along the right edge")
        self.assertTrue(all(near(channels(self.active.pixel(right - dx, bottom)), swatch, 4) for dx in range(30, 60)), "an outline runs along the bottom edge")
        outside, inside = level(0, 0), sum(swatch) / 3
        block = [(dx, dy) for dx in range(radius + 4) for dy in range(radius + 4)]
        seen = {p: (level(*p) - outside) / (inside - outside) for p in block}
        errors = {r: sum(abs(seen[p] - coverage(*p, 0, 0, r)) for p in block) for r in range(4, 21)}
        self.assertLessEqual(abs(min(errors, key=errors.get) - radius), 1, errors)

    def test_menu_rows_separator_and_frame_follow_the_chart(self):
        rows = [row for row in self.menu["rows"] if not row["separator"]]
        separators = [row for row in self.menu["rows"] if row["separator"]]
        self.assertEqual({row["height"] for row in rows}, {self.menus["menus.row.height"]})
        margin = int(self.menus["menus.separator.margin"].split()[0].removesuffix("px"))
        self.assertEqual({row["height"] for row in separators}, {self.menus["menus.separator.height"] + 2 * margin})
        self.assertEqual(self.menu["frame"], self.menus["menus.menu.padding"] + 1)

    def test_menu_background_is_crypt_at_90_percent(self):
        x = PLACE[0] + self.menu["menu_at"][0]
        y = PLACE[1] + self.windows["windows.titlebar.height"] + self.menu["menu_at"][1]
        self.assertTrue(close_to(self.active.pixel(x - 30, y - 38), self.menu["swatch"], 2), "the swatch is not under the menu")
        *tint, alpha = [float(n) for n in self.menus["menus.menu.background"].removeprefix("rgba(").rstrip(")").split(",")]
        expected = [alpha * t + (1 - alpha) * s for t, s in zip(tint, channels(self.menu["swatch"]))]
        seen = self.active.mean(x + 40, y + 3, 40, 2)
        for got, want in zip(seen, expected):
            self.assertAlmostEqual(got, want, delta=4, msg=f"menu {seen} against {expected}")



def blend(top, alpha, bottom):
    return [alpha * t + (1 - alpha) * b for t, b in zip(top, bottom)]


def near(seen, want, tolerance):
    return all(abs(a - b) <= tolerance for a, b in zip(seen, want))


def inside_corner(x, y, left, top, radius):
    if x < left or y < top:
        return False
    if x >= left + radius or y >= top + radius:
        return True
    return (x - left - radius) ** 2 + (y - top - radius) ** 2 <= radius ** 2


def coverage(px, py, left, top, radius, samples=6):
    points = [(px + (i + 0.5) / samples, py + (j + 0.5) / samples) for i in range(samples) for j in range(samples)]
    return sum(inside_corner(x, y, left, top, radius) for x, y in points) / len(points)


def corner_error(picture, left, top, radius, background, border, fill):
    worst = 0
    for py in range(int(top) - 1, int(top) + radius + 2):
        for px in range(int(left) - 1, int(left) + radius + 2):
            outer = coverage(px, py, left, top, radius)
            inner = coverage(px, py, left + 1, top + 1, radius - 1)
            expected = [inner * f + (outer - inner) * b + (1 - outer) * g for f, b, g in zip(fill, border, background)]
            worst = max(worst, max(abs(a - b) for a, b in zip(channels(picture.pixel(px, py)), expected)))
    return worst


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        place_and_activate()
        cls.at = command("rest")
        cls.rest = shot("rest")
        command("focus-button")
        cls.focus_button = shot("focus-button")
        command("focus-input")
        cls.focus_input = shot("focus-input")
        cls.widgets = load_surface("widgets")
        cls.origin = (PLACE[0], PLACE[1] + load_surface("windows")["windows.titlebar.height"])

    def spec(self, key):
        return channels(self.widgets[f"widgets.{key}"].split("solid ")[-1])

    def rect(self, name):
        x, y, width, height = self.at[name]
        return self.origin[0] + x, self.origin[1] + y, width, height

    def background(self, picture):
        x, y, width, height = self.rect("cancel")
        return channels(picture.pixel(x + width + 2, y + height // 2))

    def test_checked_checkbox_is_blood(self):
        x, y, _, _ = self.rect("checked")
        self.assertTrue(near(self.rest.mean(x + 7, y + 3, 2, 2), self.spec("checkbox.on.background.blood"), 6), self.rest.mean(x + 7, y + 3, 2, 2))

    def test_unchecked_checkbox_is_an_empty_fog_ring(self):
        x, y, width, height = self.rect("unchecked")
        background = self.background(self.rest)
        self.assertTrue(near(channels(self.rest.pixel(x + width // 2, y + height // 2)), background, 4))
        edge = max(luminance(self.rest.pixel(x + dx, y + height // 2)) for dx in range(5))
        fog = sum(self.spec("checkbox.border")) / 3
        self.assertGreaterEqual(edge, sum(background) / 3 + 0.6 * (fog - sum(background) / 3))

    def test_radio_on_is_an_art_dot(self):
        x, y, width, height = self.rect("radio_on")
        self.assertTrue(near(channels(self.rest.pixel(x + width // 2, y + height // 2)), self.spec("radio.on.dot_color.art"), 8))

    def test_radio_off_is_empty(self):
        x, y, width, height = self.rect("radio_off")
        self.assertTrue(near(channels(self.rest.pixel(x + width // 2, y + height // 2)), self.background(self.rest), 4))

    def column(self, picture, x, top, bottom):
        return [channels(picture.pixel(x, y)) for y in range(top, bottom)]

    def test_input_is_ash_with_a_seam_border(self):
        x, y, width, height = self.rect("search")
        column = self.column(self.rest, x + width - 30, y, y + height // 2 + 1)
        self.assertTrue(near(column[-1], self.spec("input.background.ash"), 3), column[-1])
        self.assertTrue(any(near(c, self.spec("input.border"), 8) for c in column), column)

    def test_focused_input_has_an_art_border_and_a_translucent_ring(self):
        x, y, width, height = self.rect("search")
        column = self.column(self.focus_input, x + width - 30, y - 4, y + height // 2)
        art = self.spec("input.focus.border_color.art")
        border = next((i for i, c in enumerate(column) if near(c, art, 16)), None)
        self.assertIsNotNone(border, column)
        ring = blend(art, 0.22, self.background(self.focus_input))
        self.assertTrue(any(near(c, ring, 8) for c in column[:border]), column[:border + 1])

    def test_button_is_ash_with_a_seam_border_and_radius_6(self):
        x, y, width, height = self.rect("cancel")
        picture, background = self.rest, self.background(self.rest)
        ash, seam = self.spec("button.background.ash"), self.spec("button.border")
        self.assertTrue(near(channels(picture.pixel(x + 14, y + height // 2)), ash, 3))
        threshold = (sum(background) + sum(seam)) / 6
        left = next((px for px in range(x, x + 10) if luminance(picture.pixel(px, y + height // 2)) >= threshold), None)
        top = next((py for py in range(y, y + 10) if luminance(picture.pixel(x + width // 2, py)) >= threshold), None)
        self.assertFalse(None in (left, top), "no border found at the button's edge")
        fits = {(radius, offset): corner_error(picture, left + offset, top + offset, radius, background, seam, ash)
                for radius in range(3, 10) for offset in (-0.5, 0, 0.5)}
        (radius, _), error = min(fits.items(), key=lambda item: item[1])
        self.assertEqual(radius, self.widgets["widgets.button.radius"], fits)
        self.assertLessEqual(error, 16)

    def test_default_button_is_blood(self):
        x, y, width, height = self.rect("apply")
        self.assertTrue(near(channels(self.rest.pixel(x + 14, y + height // 2)), self.spec("button_primary.background.blood"), 4))

    def test_focused_button_has_a_void_gap_and_an_art_ring(self):
        x, y, width, height = self.rect("cancel")
        column = self.column(self.focus_button, x + width // 3, y - 6, y + height // 2)
        seam = next((i for i, c in enumerate(column) if near(c, self.spec("button.border"), 8)), None)
        self.assertIsNotNone(seam, column)
        above = column[:seam]
        art = next((i for i, c in enumerate(above) if near(c, self.spec("button.focus.ring_outer.art"), 16)), None)
        self.assertIsNotNone(art, above)
        self.assertTrue(any(near(c, self.spec("button.focus.gap_ring.void"), 4) for c in above[art:]), above)

    def test_progress_is_6px_of_art_on_smoke(self):
        x, y, width, height = self.rect("progress")
        filled = self.column(self.rest, x + width // 4, y, y + height)
        empty = self.column(self.rest, x + width * 9 // 10, y, y + height)
        self.assertEqual(sum(near(c, self.spec("progress.fill.art"), 10) for c in filled), self.widgets["widgets.meter.height"], filled)
        self.assertEqual(sum(near(c, self.spec("meter.track.smoke"), 6) for c in empty), self.widgets["widgets.meter.height"], empty)

    def test_slider_track_fill_and_thumb(self):
        x, y, width, height = self.rect("slider_groove")
        hx, hy, hw, hh = self.rect("slider_handle")
        fill = self.column(self.rest, x + 4, y, y + height)
        track = self.column(self.rest, x + width - 4, y, y + height)
        thickness = self.widgets["widgets.slider.track.height"]
        self.assertEqual(sum(near(c, self.spec("slider.fill.background.bone"), 10) for c in fill), thickness, fill)
        self.assertEqual(sum(near(c, self.spec("slider.track.background.smoke"), 6) for c in track), thickness, track)
        centre = (hx + hw // 2, hy + hh // 2)
        ivory = self.spec("slider.thumb.background.ivory")
        self.assertTrue(near(channels(self.rest.pixel(*centre)), ivory, 8))
        middle = (sum(ivory) / 3 + luminance(self.rest.pixel(hx - 3, centre[1]))) / 2
        across = sum(luminance(self.rest.pixel(px, centre[1])) >= middle for px in range(hx - 4, hx + hw + 4))
        self.assertEqual(across, self.widgets["widgets.slider.thumb.size"])

    def test_scrollbar_floats_on_the_view_with_an_inset_rounded_thumb(self):
        x, y, width, height = self.rect("scrollbar")
        margin_end = self.widgets["widgets.scrollbar.right"]
        bar_width = self.widgets["widgets.scrollbar.width"]
        self.assertEqual(width, bar_width + margin_end)
        tx, ty, tw, th = self.rect("scrollbar_thumb")
        self.assertEqual(ty - y, self.widgets["widgets.scrollbar.top"])
        view = channels(self.rest.pixel(x - 12, ty + th // 2))
        row = [channels(self.rest.pixel(px, ty + th // 2)) for px in range(x, x + width)]
        thumb = blend(channels("#f2ebe9"), 0.18, view)
        inset = self.widgets["widgets.scrollbar.thumb.inset_x"]
        expected = [False] * inset + [True] * (bar_width - 2 * inset) + [False] * (inset + margin_end)
        self.assertEqual([near(c, thumb, 4) for c in row], expected, row)
        for c, is_thumb in zip(row, expected):
            if not is_thumb:
                self.assertTrue(near(c, view, 2), f"{row}: the view surface does not reach under the bar")
        first = [luminance(self.rest.pixel(px, ty)) for px in range(x + inset, x + bar_width - inset)]
        self.assertLess(first[0], max(first), first)

if __name__ == "__main__":
    unittest.main()
