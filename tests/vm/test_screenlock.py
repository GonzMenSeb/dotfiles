import base64
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from generate import greeter
from generate.chart import load_surface
from tests.vm import greeters, vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pixels import Picture, channels, close_to, luminance, runs

LOCK = load_surface("lock")
METRICS = greeter.lock_metrics()
BACKDROP_POINTS = [(column, row) for column in (0.06, 0.16, 0.26, 0.74, 0.84, 0.94) for row in (0.10, 0.45, 0.70, 0.90)]
PASSWORD = "fedora"
SETTLE = 0.6
COLON_SAMPLES = 40
GLYPH_GAP = 4
AUTH_POLLS = 10


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


def layout(width):
    date_box = METRICS["dateSize"] * METRICS["stageLineHeight"]
    digits_box = METRICS["digitSize"] * METRICS["digitLineHeight"]
    row_top = METRICS["clockTop"] + date_box + METRICS["digitsMarginTop"]
    first_dot = row_top + (digits_box - 2 * METRICS["colonDot"] - METRICS["colonGap"]) / 2 + METRICS["colonDot"] / 2
    pill_top = METRICS["pillTop"]
    return {"centre": width / 2, "date_box": date_box, "digits_box": digits_box, "row_top": row_top,
            "dots": (first_dot, first_dot + METRICS["colonDot"] + METRICS["colonGap"]),
            "hairline": row_top + digits_box + METRICS["hairlineMarginTop"],
            "pill_left": (width - METRICS["pillWidth"]) / 2, "pill_top": pill_top,
            "pill_middle": pill_top + METRICS["pillHeight"] / 2,
            "hint_top": pill_top + METRICS["pillHeight"] + METRICS["hintMarginTop"]}


def red_blob(picture, centre_x, centre_y, reach=10):
    points = [(x, y) for y in range(round(centre_y) - reach, round(centre_y) + reach) for x in range(round(centre_x) - reach, round(centre_x) + reach)]
    score = {point: channels(picture.pixel(*point))[0] - channels(picture.pixel(*point))[1] for point in points}
    peak = max(score.values())
    hits = [point for point, value in score.items() if value >= 0.85 * peak]
    return sum(x for x, _ in hits) / len(hits) + 0.5, sum(y for _, y in hits) / len(hits) + 0.5


def corner_boxes(width, height):
    right, bottom = width - METRICS["cornerRight"], height - METRICS["cornerRightBottom"]
    step = METRICS["ghostWidth"] + METRICS["cornerRightGap"]
    buttons = [(right - step * (2 - slot) - METRICS["ghostWidth"], bottom - METRICS["ghostHeight"],
                right - step * (2 - slot), bottom) for slot in range(3)]
    return buttons


def rendered_glyph(name, colour, size):
    command = (f"cd ~/dotfiles && python3 -c \"from generate import greeter; print(greeter.glyph('{name}', '{colour}'))\" "
               f"| rsvg-convert -w {size} -h {size} -f png | base64 -w0")
    pixels = subprocess.run(["convert", "png:-", "-depth", "8", "rgba:-"], input=base64.b64decode(guest(command)), capture_output=True, check=True).stdout
    return size, size, pixels


def glyph_difference(picture, reference, left, top, drawn, colour_rgb):
    width, height, rgba = drawn
    total = 0.0
    for row in range(height):
        for column in range(width):
            alpha = rgba[4 * (row * width + column) + 3] / 255
            under = channels(reference.pixel(left + column, top + row))
            seen = channels(picture.pixel(left + column, top + row))
            total += sum(abs(s - (c * alpha + u * (1 - alpha))) for s, c, u in zip(seen, colour_rgb, under)) / 3
    return total / (width * height)


def art_over(opacity, under):
    red, green, blue = channels(LOCK["lock.clock.colon.dot_color"])
    return greeters.blend(f"rgba({red},{green},{blue},{opacity})", under)


class ScreenLock(unittest.TestCase):
    picture = reference = None

    @classmethod
    def setUpClass(cls):
        cls.first = first_install()
        vm.reboot()
        primary = next(output for output in vm.outputs() if output["primary"])
        vm.pointer(primary["x"] + primary["width"] // 2, primary["y"] + primary["height"] // 2)

    def test_10_lock_loads_the_ichor_qml(self):
        vm.lock()
        picture = Picture(vm.screendump(Path(tempfile.mkdtemp()) / "lock.png"))
        reference = greeters.reference_backdrop(picture.width, picture.height, LOCK["lock.lockscreen.overlay.background"])
        for column, row in BACKDROP_POINTS:
            x, y = int(column * picture.width), int(row * picture.height)
            self.assertTrue(close_to(picture.pixel(x, y), reference.pixel(x, y), 4), (x, y, picture.pixel(x, y), reference.pixel(x, y)))
        self.assertEqual(guest("journalctl --user -b --no-pager | grep -c 'Failed to load lockscreen QML'"), "0")

    def unlocks(self):
        vm.type_text(f"{PASSWORD}\n")
        gone = lambda: not vm.is_locked() and vm.ssh(f"pgrep -x {vm.LOCKER_COMM}", check=False).returncode != 0
        self.assertTrue(vm.wait_until(gone, 10), "the session stayed locked after the password")

    def test_11_password_unlocks(self):
        self.unlocks()

    def test_12_plasmashell_keeps_its_shell(self):
        shell = guest("kreadconfig6 --file plasmashellrc --group Shell --key ShellPackage")
        self.assertIn(shell, ("", "org.kde.plasma.desktop"))
        plasmashell = "$(pgrep -u $(id -u) -x plasmashell | head -n 1)"
        self.assertEqual(guest(f"tr '\\0' '\\n' </proc/{plasmashell}/environ | grep -c '^PLASMA_DEFAULT_SHELL='"), "0")
        self.assertEqual(guest("ls ~/.config/plasma-*-appletsrc | xargs -n1 basename").split(), ["plasma-org.kde.plasma.desktop-appletsrc"])
        self.assertEqual(int(vm.plasma_eval("print(panels().length)")), len(vm.outputs()))

    def test_13_second_install_changes_nothing(self):
        second = run_install()
        self.assertEqual(exit_code(second), 0, second)
        self.assertIn("ichor: system changed=0", second)
        self.assertIn("ichor: session changed=0", second)

    def lock_and_keep(self):
        vm.lock()
        picture = Picture(vm.screendump(Path(tempfile.mkdtemp()) / "lock.png"))
        type(self).picture = picture
        type(self).reference = greeters.reference_backdrop(picture.width, picture.height, LOCK["lock.lockscreen.overlay.background"])

    def snapshot(self):
        time.sleep(SETTLE)
        return Picture(vm.screendump(Path(tempfile.mkdtemp()) / "lock.png"))

    def geometry(self):
        return layout(self.picture.width)

    def test_20_lock(self):
        self.lock_and_keep()

    def test_21_colon_dots_sit_where_the_css_puts_them(self):
        g = self.geometry()
        self.assertAlmostEqual(g["date_box"], 16.8, places=2)
        self.assertAlmostEqual(g["row_top"], 164.8, places=2)
        self.assertAlmostEqual(g["digits_box"], 111.6, places=2)
        for expected in g["dots"]:
            x, y = red_blob(self.picture, g["centre"], expected)
            self.assertAlmostEqual(x, g["centre"], delta=1)
            self.assertAlmostEqual(y, expected, delta=1)

    def test_22_colon_breathes(self):
        g = self.geometry()
        x, y = round(g["centre"]), round(g["dots"][0])
        under = self.reference.pixel(x, y)
        full, low = channels(art_over(1, under))[0], channels(art_over(METRICS["colonTo"], under))[0]
        reds = []
        for _ in range(COLON_SAMPLES):
            reds.append(channels(self.snapshot().pixel(x, y))[0])
            if max(reds) - min(reds) >= (full - low) / 2 and abs(max(reds) - full) <= 10:
                break
            time.sleep(0.13)
        self.assertGreaterEqual(max(reds) - min(reds), (full - low) / 2, reds)
        self.assertLessEqual(abs(max(reds) - full), 10, reds)

    def test_23_hours_follow_their_gradient(self):
        g = self.geometry()
        stops = greeter.gradient_stops(LOCK["lock.clock.hours.gradient"])
        top, box = g["row_top"], g["digits_box"]
        left, right = int(g["centre"] - 330), int(g["centre"] - 30)
        tested = 0
        for y in range(int(top) + 1, int(top + box)):
            brightest = max(((x, self.picture.pixel(x, y)) for x in range(left, right)), key=lambda found: luminance(found[1]))
            if luminance(brightest[1]) - luminance(self.reference.pixel(brightest[0], y)) <= 40:
                continue
            wanted = greeter.gradient_at(stops, (y + 0.5 - top) / box)
            if luminance(brightest[1]) < 0.8 * luminance(wanted):
                continue
            tested += 1
            self.assertTrue(close_to(brightest[1], wanted, 10), (y, brightest[1], wanted))
        self.assertGreater(tested, 20)

    def test_23_minutes_are_darker_than_hours(self):
        g = self.geometry()
        ceiling = channels(LOCK["lock.clock.minutes.gradient_top"])
        top, box = int(g["row_top"]), int(g["digits_box"])
        found = [self.picture.pixel(x, y) for y in range(top, top + box) for x in range(int(g["centre"] + 30), int(g["centre"] + 330))]
        for index in range(3):
            self.assertLessEqual(max(channels(colour)[index] for colour in found), ceiling[index] + 6)

    def test_24_hairline(self):
        g = self.geometry()
        x = round(g["centre"])
        rows = (int(g["hairline"]), int(g["hairline"]) + 1)
        y = max(rows, key=lambda row: channels(self.picture.pixel(x, row))[0] - channels(self.picture.pixel(x, row))[1])
        wanted = greeters.blend(METRICS["hairlinePeak"], self.reference.pixel(x, y))
        self.assertTrue(close_to(self.picture.pixel(x, y), wanted, 4), (self.picture.pixel(x, y), wanted))
        for side in (x - 90, x + 90):
            self.assertTrue(close_to(self.picture.pixel(side, y), self.reference.pixel(side, y), 4), (side, y))

    def test_25_pill_box_fill_and_submit(self):
        g, picture = self.geometry(), self.picture
        probe = round(g["centre"]) - 100
        top = max(range(int(g["pill_top"]) - 4, int(g["pill_top"]) + 6), key=lambda y: luminance(picture.pixel(probe, y)))
        bottom_guess = int(g["pill_top"] + METRICS["pillHeight"])
        bottom = max(range(bottom_guess - 6, bottom_guess + 4), key=lambda y: luminance(picture.pixel(probe, y)))
        self.assertAlmostEqual(top, g["pill_top"], delta=1)
        self.assertAlmostEqual(bottom + 1 - top, METRICS["pillHeight"], delta=1)
        middle = round(g["pill_middle"])
        left = max(range(round(g["pill_left"]) - 5, round(g["pill_left"]) + 5), key=lambda x: luminance(picture.pixel(x, middle)))
        right_edge = round(g["pill_left"] + METRICS["pillWidth"])
        right = max(range(right_edge - 5, right_edge + 5), key=lambda x: luminance(picture.pixel(x, middle)))
        self.assertAlmostEqual(right + 1 - left, METRICS["pillWidth"], delta=1)
        glass = greeters.blurred_glass(self.reference, (probe - 1, middle - 1, probe + 1, middle + 1), METRICS["pillFill"])
        self.assertTrue(close_to(picture.pixel(probe, middle), glass, 6), (picture.pixel(probe, middle), glass))
        submit = round(g["pill_left"] + METRICS["pillWidth"] - METRICS["pillPaddingRight"] - METRICS["submitSize"] / 2) - 10
        self.assertTrue(close_to(picture.pixel(submit, middle), METRICS["submitColour"], 3), picture.pixel(submit, middle))

    def test_26_typing_shows_one_mask_dot_per_key(self):
        g = self.geometry()
        vm.type_text("abc")
        picture = self.snapshot()
        start = round(g["pill_left"] + METRICS["pillPaddingLeft"])
        found = []
        for y in range(round(g["pill_middle"]) - 4, round(g["pill_middle"]) + 5):
            found = runs(picture, [(x, y) for x in range(start, start + 120)], lambda colour: close_to(colour, METRICS["maskColour"], 40))
            if len(found) == 3:
                break
        self.assertEqual(len(found), 3, found)
        advance = greeters.text_width(METRICS["maskGlyph"], METRICS["maskSize"], 400) + METRICS["maskTracking"]
        for first, second in zip(found, found[1:]):
            self.assertAlmostEqual(second[0] - first[0], advance, delta=1)
        vm.key("tap", "backspace", "backspace", "backspace")

    def test_27_wrong_password_keeps_it_locked(self):
        g = self.geometry()
        vm.type_text("wrong\n")
        inside = (round(g["pill_left"] + METRICS["pillPaddingLeft"]), round(g["pill_top"]) + 4,
                  round(g["pill_left"] + METRICS["pillWidth"] - METRICS["pillPaddingRight"] - METRICS["submitSize"] - METRICS["pillGap"]),
                  round(g["pill_top"] + METRICS["pillHeight"]) - 4)
        picture = self.snapshot()
        for _ in range(AUTH_POLLS):
            if greeters.ink(picture, inside, METRICS["maskColour"], 40) is None:
                break
            time.sleep(1)
            picture = self.snapshot()
        self.assertTrue(vm.is_locked())
        self.assertIsNone(greeters.ink(picture, inside, METRICS["maskColour"], 40), "the typed password was not cleared")
        hint = (round(g["pill_left"]), int(g["hint_top"]) - 2, round(g["pill_left"] + METRICS["pillWidth"]),
                int(g["hint_top"] + METRICS["hintSize"] * METRICS["stageLineHeight"]) + 3)
        alarm = greeters.ink(picture, hint, METRICS["alarm"], 24)
        self.assertIsNotNone(alarm, "no alarm-coloured message under the pill")
        self.assertGreaterEqual(alarm[4], 3)

    def test_28_hint_names_the_login_user(self):
        g = self.geometry()
        vm.key("tap", "a", "backspace")
        picture = self.snapshot()
        hint = (round(g["pill_left"]) - 40, int(g["hint_top"]) - 2, round(g["pill_left"] + METRICS["pillWidth"]) + 40,
                int(g["hint_top"] + METRICS["hintSize"] * METRICS["stageLineHeight"]) + 3)
        found = greeters.ink(picture, hint, METRICS["hintColour"], 60)
        self.assertIsNotNone(found, "no hint text")
        wanted = greeters.text_width(f"{guest('id -un')}{METRICS['hintSeparator']}{METRICS['hintPasswordOnly']}", METRICS["hintSize"], 400)
        self.assertAlmostEqual(found[2] - found[0] + 1, wanted, delta=4)

    def test_29_password_unlocks(self):
        self.unlocks()

    def test_30_lock(self):
        self.lock_and_keep()

    def test_31_left_corner_shows_layout_and_wired_network(self):
        picture, reference = self.picture, self.reference
        icon, gap = METRICS["cornerIconSize"], METRICS["cornerGap"]
        left, top = METRICS["cornerLeft"], picture.height - METRICS["cornerLeftBottom"] - icon
        kbd = greeters.ink(picture, (left, top, left + icon, top + icon), METRICS["cornerColour"], 20)
        self.assertIsNotNone(kbd)
        self.assertGreaterEqual(kbd[4], 5)
        label = left + icon + gap
        self.assertIsNotNone(greeters.ink(picture, (label, top - 2, label + 40, top + icon + 2), METRICS["cornerColour"], 60), "no layout label")
        wanted = greeters.text_width("US", METRICS["cornerSize"], 400)
        network = round(label + wanted + gap)
        fog = channels(METRICS["cornerColour"])
        drawn = rendered_glyph("net", METRICS["cornerColour"], icon)
        best = min(glyph_difference(picture, reference, network + dx, top + dy, drawn, fog) for dx in range(-4, 5) for dy in range(-2, 3))
        self.assertLessEqual(best, 10)

    def test_32_right_corner_has_three_ghost_buttons(self):
        for slot, box in enumerate(corner_boxes(self.picture.width, self.picture.height)):
            found = greeters.ink(self.picture, tuple(int(value) for value in box), METRICS["ghostColour"], 60)
            self.assertIsNotNone(found, f"no bone pixels in ghost button {slot}")
            self.assertGreaterEqual(found[4], 6, (slot, box))

    def menu_region(self):
        left, top, right, _ = corner_boxes(self.picture.width, self.picture.height)[2]
        rows = 2 * METRICS["menuRowHeight"] + 2 * METRICS["menuPadding"]
        return int(right - 160), int(top - METRICS["cornerRightGap"] - rows), int(right), int(top - METRICS["cornerRightGap"])

    def test_33_power_opens_a_menu_first(self):
        left, top, right, bottom = corner_boxes(self.picture.width, self.picture.height)[2]
        vm.click(int((left + right) / 2), int((top + bottom) / 2))
        time.sleep(1)
        self.assertTrue(vm.is_locked())
        self.assertTrue(vm.running())
        opened = self.snapshot()
        region = self.menu_region()
        rows = [y for y in range(region[1], region[3]) if greeters.ink(opened, (region[0], y, region[2], y + 1), METRICS["menuRowColour"], 40)]
        groups, start = [], rows[0]
        for before, after in zip(rows, rows[1:] + [None]):
            if after is None or after - before > GLYPH_GAP:
                groups.append((start + before) / 2)
                start = after
        self.assertEqual(len(groups), 2, groups)
        self.assertAlmostEqual(groups[1] - groups[0], METRICS["menuRowHeight"], delta=1)
        vm.key("tap", "esc")
        time.sleep(1)
        for offset in (-20, 0):
            vm.fedora_vm("pointer", str(self.picture.width // 2 + offset), str(self.picture.height // 2))
        closed = self.snapshot()
        for x in range(region[0], region[2], 3):
            for y in range(region[1], region[3], 3):
                self.assertTrue(close_to(closed.pixel(x, y), self.picture.pixel(x, y), 4), (x, y))

    def test_35_unlock(self):
        self.unlocks()

    def test_9_restart_from_the_lock_reaches_the_greeter(self):
        vm.lock()
        left, top, right, bottom = corner_boxes(self.picture.width, self.picture.height)[2]
        vm.click(int((left + right) / 2), int((top + bottom) / 2))
        time.sleep(1)
        region = self.menu_region()
        vm.click(region[2] - 40, region[1] + METRICS["menuPadding"] + METRICS["menuRowHeight"] // 2)
        self.assertTrue(vm.wait_until(lambda: vm.ssh("true", check=False).returncode != 0, 120), "the guest did not go down")
        vm.fedora_vm("unlock")
        vm.greeter()
        vm.login()
        self.assertTrue(vm.wait_until(lambda: vm.ssh("pgrep -x plasmashell", check=False).returncode == 0, 120), "no session after the restart")


if __name__ == "__main__":
    unittest.main()
