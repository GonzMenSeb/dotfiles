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


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        vm.ssh("rpm -q python3-pyqt6 >/dev/null || sudo dnf install -y -q python3-pyqt6")
        vm.in_session("(nohup python3 ~/dotfiles/tests/vm/gallery.py >/tmp/gallery.log 2>&1 &)")
        settle(lambda: vm.window_info(GALLERY), "the gallery window")
        vm.kwin_script(PLACE_WINDOW, "ichor-place")
        settle(lambda: vm.ssh("test -s /tmp/ichor-gallery.json", check=False).returncode == 0, "the gallery menu")
        time.sleep(1)
        cls.frame = vm.window_info(GALLERY)
        cls.menu = json.loads(vm.ssh("cat /tmp/ichor-gallery.json").stdout)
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

    @classmethod
    def tearDownClass(cls):
        vm.in_session("pkill -f '[t]ests/vm/gallery.py'")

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


if __name__ == "__main__":
    unittest.main()
