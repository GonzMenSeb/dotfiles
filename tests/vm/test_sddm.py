import math
import re
import tempfile
import time
import unittest
from pathlib import Path

from generate import greeter, shadow
from generate.chart import load_surface
from tests.vm import greeters, vm
from tests.vm.bench import first_install
from tests.vm.pixels import Picture, channels, close_to

LOGIN = load_surface("lock")
METRICS = greeter.login_metrics()
BACKDROP_POINTS = [(column, row) for column in (0.08, 0.22, 0.36, 0.64, 0.78, 0.92) for row in (0.10, 0.45, 0.70, 0.90)]


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


def layout(width, height):
    column = (width - METRICS["columnWidth"]) / 2
    avatar = METRICS["avatarSize"]
    name_top = METRICS["columnTop"] + avatar + METRICS["nameMarginTop"]
    name_box = METRICS["nameSize"] * METRICS["stageLineHeight"]
    field_top = name_top + name_box + METRICS["fieldMarginTop"]
    session_top = field_top + METRICS["fieldHeight"] + METRICS["sessionRowMarginTop"]
    session_box = METRICS["sessionItemSize"] * METRICS["stageLineHeight"]
    return {"column": column, "avatar_left": column + (METRICS["columnWidth"] - avatar) / 2, "avatar_top": METRICS["columnTop"],
            "name_top": name_top, "name_box": name_box, "field_top": field_top, "session_top": session_top, "session_box": session_box,
            "hint_top": session_top + session_box + METRICS["hintMarginTop"]}


def reddish(colour):
    red, green, _ = channels(colour)
    return red - green > 70


class Sddm(unittest.TestCase):
    picture = reference = None

    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_1_switched_for_the_next_boot(self):
        self.assertEqual(guest("systemctl is-enabled sddm.service"), "enabled")
        self.assertEqual(guest("systemctl is-enabled plasmalogin.service"), "disabled")
        written = int(guest("stat -c %Y /etc/sddm.conf.d/90-ichor.conf"))
        if int(guest("date -d \"$(uptime -s)\" +%s")) < written:
            self.assertEqual(guest("systemctl is-active plasmalogin.service"), "active")
            started = int(guest("date -d \"$(systemctl show -p ActiveEnterTimestamp --value plasmalogin.service)\" +%s"))
            self.assertLess(started, written, "plasmalogin was restarted after the switch")
        self.assertIn("sddm-wayland-plasma", guest("sudo dnf versionlock list"))

    def test_2_reboot_shows_the_ichor_greeter(self):
        vm.reboot(login=False)
        shot = vm.screendump(Path(tempfile.mkdtemp()) / "greeter.png")
        picture = Picture(shot)
        reference = greeters.reference_backdrop(picture.width, picture.height, LOGIN["lock.login.overlay.background"])
        type(self).picture, type(self).reference = picture, reference
        for column, row in BACKDROP_POINTS:
            x, y = int(column * picture.width), int(row * picture.height)
            self.assertTrue(close_to(picture.pixel(x, y), reference.pixel(x, y), 4), (x, y, picture.pixel(x, y), reference.pixel(x, y)))

    def geometry(self):
        return layout(self.picture.width, self.picture.height)

    def test_2a_avatar_rings(self):
        g, size = self.geometry(), METRICS["avatarSize"]
        centre_x, centre_y = round(g["avatar_left"] + size / 2), round(g["avatar_top"] + size / 2)
        inner = self.picture.pixel(centre_x, centre_y - 57)
        self.assertTrue(close_to(inner, LOGIN["lock.login.avatar.ring_inner.ox"], 3), inner)
        x, y = centre_x, centre_y - 60
        box = (g["avatar_left"], g["avatar_top"], g["avatar_left"] + size, g["avatar_top"] + size)
        cast = shadow.alpha(greeter.layers(LOGIN["lock.login.avatar.shadow"])[0], box, size / 2, x + 0.5, y + 0.5)
        under = greeters.blend(f"rgba(0,0,0,{cast})", self.reference.pixel(x, y))
        outer = greeters.blend(LOGIN["lock.login.avatar.ring_outer"], under)
        self.assertTrue(close_to(self.picture.pixel(x, y), outer, 4), (self.picture.pixel(x, y), outer))
        left, top = 930, centre_y
        distance = math.hypot(left + 0.5 - g["avatar_left"] - METRICS["avatarCentreX"], top + 0.5 - g["avatar_top"] - METRICS["avatarCentreY"])
        disc = greeters.mix(METRICS["avatarHighlight"], METRICS["avatarBase"], min(1.0, distance / METRICS["avatarGradientRadius"]))
        self.assertTrue(close_to(self.picture.pixel(left, top), disc, 4), (self.picture.pixel(left, top), disc))

    def test_2b_field_box_and_focus(self):
        g = self.geometry()
        left, probe = g["column"], round(g["column"]) + 200
        edges = [y for y in range(round(g["field_top"]) - 12, round(g["field_top"]) + 60) if reddish(self.picture.pixel(probe, y))]
        self.assertAlmostEqual(edges[0], g["field_top"], delta=1)
        self.assertAlmostEqual(edges[-1] + 1 - edges[0], METRICS["fieldHeight"], delta=1)
        ring_row = int(g["field_top"]) - 2
        ring = greeters.blend(METRICS["fieldRing"], self.reference.pixel(probe, ring_row))
        self.assertTrue(close_to(self.picture.pixel(probe, ring_row), ring, 4), (self.picture.pixel(probe, ring_row), ring))
        centre_y = round(g["field_top"] + METRICS["fieldHeight"] / 2)
        submit_x = round(left + METRICS["columnWidth"] - METRICS["fieldPaddingRight"] - METRICS["submitSize"] / 2) - 10
        self.assertTrue(close_to(self.picture.pixel(submit_x, centre_y), METRICS["submitFill"], 3), self.picture.pixel(submit_x, centre_y))
        glass = greeters.blurred_glass(self.reference, (probe - 1, centre_y - 1, probe + 1, centre_y + 1), METRICS["fieldFill"])
        self.assertTrue(close_to(self.picture.pixel(probe, centre_y), glass, 6), (self.picture.pixel(probe, centre_y), glass))

    def test_2c_name_and_session_row(self):
        g = self.geometry()
        columns = (round(g["column"]), round(g["column"] + METRICS["columnWidth"]))
        name = greeters.ink(self.picture, (columns[0], 300, columns[1], 356), METRICS["nameColour"], 24)
        self.assertIsNotNone(name, "no ivory name")
        self.assertGreaterEqual(name[1], g["name_top"] - 2)
        self.assertLessEqual(name[3], g["name_top"] + g["name_box"] + 2)
        row = (columns[0], int(g["session_top"]) - 2, columns[1], int(g["session_top"] + g["session_box"]) + 3)
        middle = round(self.picture.width / 2)
        for side in ((row[0], row[1], middle, row[3]), (middle, row[1], row[2], row[3])):
            found = greeters.ink(self.picture, side, METRICS["sessionColour"], 40)
            self.assertIsNotNone(found, f"no fog in the session row on {side}")
            self.assertGreaterEqual(found[1], g["session_top"] - 2)
            self.assertLessEqual(found[3], g["session_top"] + g["session_box"] + 2)

    def test_2d_corners(self):
        picture = self.picture
        right, bottom = picture.width - METRICS["cornerRight"], picture.height - METRICS["cornerRightBottom"]
        for slot in range(3):
            edge = right - (METRICS["ghostWidth"] + METRICS["cornerRightGap"]) * (2 - slot)
            box = (edge - METRICS["ghostWidth"], bottom - METRICS["ghostHeight"], edge, bottom)
            found = greeters.ink(picture, tuple(int(value) for value in box), LOGIN["lock.login.corner_right.button.color.bone"], 60)
            self.assertIsNotNone(found, f"no bone pixels in ghost button {slot}")
            self.assertGreaterEqual(found[4], 6, (slot, box))
        line = METRICS["cornerSize"] * METRICS["stageLineHeight"]
        floor = picture.height - METRICS["cornerLeftBottom"]
        mark = greeters.ink(picture, (METRICS["cornerLeft"] - 8, int(floor - line) - 6, METRICS["cornerLeft"] + METRICS["cornerIconSize"] + 2, floor + 6),
                            METRICS["cornerColour"], 60)
        self.assertIsNotNone(mark, "no mark in the bottom-left corner")
        self.assertGreaterEqual(mark[0], METRICS["cornerLeft"] - 2)
        self.assertLessEqual(mark[0], METRICS["cornerLeft"] + METRICS["cornerIconSize"] / 2)
        self.assertGreaterEqual(mark[1], floor - line - 2)
        self.assertLessEqual(mark[3], floor + 2)

    def test_3_greeter_uses_bibata_and_reads_its_facts(self):
        pid = guest("pgrep -u sddm -x kwin_wayland").split()[0]
        environment = dict(line.split("=", 1) for line in guest(f"sudo cat /proc/{pid}/environ | tr '\\0' '\\n'").splitlines() if "=" in line)
        self.assertEqual(environment.get("XCURSOR_THEME"), "Bibata-Modern-Classic")
        self.assertEqual(environment.get("XCURSOR_SIZE"), "24")
        for directory in environment.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
            if guest(f"test -e {directory}/icons/Bibata-Modern-Classic/cursors/left_ptr && echo yes") == "yes":
                break
        else:
            self.fail("the greeter compositor cannot see Bibata-Modern-Classic in its XDG_DATA_DIRS")
        kernel = ".".join(guest("uname -r").split(".")[:2])
        self.assertEqual(guest("cat /etc/ichor/greeter-facts.conf"), f"[General]\nos=fedora\nkernel={kernel}")

    def test_4_wrong_password_keeps_the_greeter(self):
        vm.type_text("wrong\n")
        time.sleep(4)
        self.assertEqual(guest("pgrep -x plasmashell"), "", "a wrong password started a session")
        picture = Picture(vm.screendump(Path(tempfile.mkdtemp()) / "wrong.png"))
        g = self.geometry()
        inside = (round(g["column"] + METRICS["fieldPaddingLeft"]), round(g["field_top"]) + 4,
                  round(g["column"] + METRICS["columnWidth"] - METRICS["fieldPaddingRight"] - METRICS["submitSize"] - METRICS["fieldGap"]),
                  round(g["field_top"] + METRICS["fieldHeight"]) - 4)
        self.assertIsNone(greeters.ink(picture, inside, METRICS["passwordColour"], 40), "the typed password was not cleared")
        hint = (round(g["column"]), int(g["hint_top"]) - 2, round(g["column"] + METRICS["columnWidth"]),
                int(g["hint_top"] + METRICS["hintSize"] * METRICS["stageLineHeight"]) + 3)
        alarm = greeters.ink(picture, hint, METRICS["alarm"], 24)
        self.assertIsNotNone(alarm, "no alarm-coloured message under the field")
        self.assertGreaterEqual(alarm[4], 3)

    def test_5_password_logs_in(self):
        vm.login()
        self.assertTrue(guest("pgrep -x plasmashell"), "no plasmashell after the greeter login")

    def test_6_no_denials(self):
        denials = guest("sudo ausearch -m avc -ts boot 2>/dev/null")
        for line in denials.splitlines():
            self.assertNotRegex(line, r'comm="(sddm|kwin_wayland)', line)

    def test_corner_names_the_running_kernel(self):
        kernel = ".".join(guest("uname -r").split(".")[:2])
        system = guest(". /etc/os-release; echo $ID")
        wanted = greeters.text_width(system + LOGIN["lock.login.corner_left.separator"] + kernel, METRICS["cornerSize"], 400)
        left = METRICS["cornerLeft"] + METRICS["cornerIconSize"] + METRICS["cornerGap"]
        floor = self.picture.height - METRICS["cornerLeftBottom"]
        found = greeters.ink(self.picture, (left - 2, int(floor - 20), left + 400, int(floor) + 4), METRICS["cornerColour"], 60)
        self.assertIsNotNone(found, "no corner text")
        self.assertAlmostEqual(found[2] - found[0] + 1, wanted, delta=3)
        output = vm.in_session("timeout 5 sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/ichor 2>&1")
        self.assertIsNone(re.search(r"themes/ichor/\S*\.qml", output), output)


if __name__ == "__main__":
    unittest.main()
