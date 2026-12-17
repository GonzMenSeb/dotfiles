import base64
import re
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from generate import lookandfeel
from tests.vm import ghostty as window, vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pictures import runs
from tests.vm.pixels import Picture, channels, close_to

METRICS = lookandfeel.splash_metrics()
PACKAGE = "/usr/local/share/plasma/look-and-feel/org.ichor.desktop/contents/splash"
SPLASH_EFFECT = "ichor_login"
STAGE_FILLS = (3, 4, 5)
TEST_DROPIN = "~/.config/systemd/user/plasma-ksplash.service.d/zz-ichor-test.conf"
OWN_PATHS = ("sddm/themes/ichor", "org.ichor.lockscreen", "org.ichor.desktop", "ichor_login")
QML_FAULT = re.compile(r"Error|TypeError|ReferenceError|is not defined")
WATCHED_COMMS = r'comm="(sddm|kwin_wayland|kscreenlocker_g|ichor-greeter-f)'
CLOCK = re.compile(r"\d\d:\d\d:\d\d\.\d+")


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


def screen():
    found = vm.outputs()
    return next((output for output in found if output["primary"]), found[0])


def hairline_row(output):
    return output["y"] + METRICS["markTop"] + METRICS["markSize"] + METRICS["hairlineMarginTop"]


def hairline_left(output):
    return output["x"] + (output["width"] - METRICS["hairlineWidth"]) // 2


def fill_length(picture, output):
    row, left = hairline_row(output), hairline_left(output)
    points = [(x, row) for x in range(left - 4, left + METRICS["hairlineWidth"] + 4)]
    found = runs(picture, points, lambda colour: close_to(colour, METRICS["fill"], 12))
    return max((length for _, length in found), default=0)


def fetch(command, name):
    path = Path(tempfile.mkdtemp()) / name
    path.write_bytes(base64.b64decode(guest(command)))
    return path


def references(width, height, mark_left):
    size = METRICS["markSize"]
    grain = fetch(f"base64 -w0 {PACKAGE}/images/grain.png", "grain.png")
    mark = fetch(f"rsvg-convert -w {size} -h {size} {PACKAGE}/images/mark.svg | base64 -w0", "mark.png")
    plain, marked = grain.with_name("plain.png"), grain.with_name("marked.png")
    subprocess.run(["convert", "-size", f"{width}x{height}", f"xc:{METRICS['background']}",
                    "(", "-size", f"{width}x{height}", f"tile:{grain}", "-channel", "A", "-evaluate", "multiply",
                    str(METRICS["grainOpacity"]), "+channel", ")", "-composite", str(plain)], check=True)
    subprocess.run(["convert", str(plain), str(mark), "-geometry", f"+{mark_left}+{METRICS['markTop']}", "-composite", str(marked)], check=True)
    return Picture(plain), Picture(marked)


def mean_abs_difference(first, first_origin, second, second_origin, size):
    total = 0
    for dy in range(size):
        for dx in range(size):
            drawn = channels(first.pixel(first_origin[0] + dx, first_origin[1] + dy))
            wanted = channels(second.pixel(second_origin[0] + dx, second_origin[1] + dy))
            total += sum(abs(a - b) for a, b in zip(drawn, wanted))
    return total / (3 * size * size)


class Splash(unittest.TestCase):
    seen = None

    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    @classmethod
    def watch_test_mode(cls):
        if cls.seen is not None:
            return cls.seen
        guest("pkill -x ksplashqml")
        vm.in_session("(nohup ksplashqml --test org.ichor.desktop >/tmp/ksplash-test.log 2>&1 &)")
        output, cls.seen = screen(), []
        started = time.monotonic()
        while time.monotonic() - started < 12:
            picture = Picture(vm.screendump(Path(tempfile.mkdtemp()) / "splash.png"))
            cls.seen.append((fill_length(picture, output), picture))
            if not guest("pgrep -x ksplashqml"):
                break
        return cls.seen

    def test_1_effects_swapped(self):
        loaded, supported = window.effect_state(SPLASH_EFFECT)
        self.assertEqual(loaded, supported)
        self.assertEqual(window.effect_state("login")[0], False)
        for key, value in (("ichor_loginEnabled", "true"), ("loginEnabled", "false")):
            self.assertEqual(guest(f"kreadconfig6 --file kwinrc --group Plugins --key {key}"), value)

    def test_2_test_mode_fills_in_three_steps(self):
        seen = self.watch_test_mode()
        lengths = [length for length, _ in seen]
        output = screen()
        step = METRICS["hairlineWidth"] / 5
        order = []
        for stage in STAGE_FILLS:
            wanted = step * stage
            hit = next((index for index, (length, _) in enumerate(seen) if abs(length - wanted) <= 2), None)
            self.assertIsNotNone(hit, f"no screenshot shows the {wanted:.0f} px fill of stage {stage}: {lengths}")
            order.append(hit)
            if wanted < METRICS["hairlineWidth"]:
                rest = seen[hit][1].pixel(hairline_left(output) + round(wanted) + 6, hairline_row(output))
                self.assertTrue(close_to(rest, METRICS["track"], 3), (stage, rest))
        self.assertEqual(order, sorted(order), lengths)

    def test_3_test_mode_draws_the_mark_on_grained_abyss(self):
        output = screen()
        picture = next(picture for length, picture in self.watch_test_mode() if length)
        size = METRICS["markSize"]
        mark_left = (output["width"] - size) // 2
        plain, marked = references(output["width"], output["height"], mark_left)
        difference = mean_abs_difference(picture, (output["x"] + mark_left, output["y"] + METRICS["markTop"]), marked, (mark_left, METRICS["markTop"]), size)
        self.assertLessEqual(difference, 6)
        patch = (40, output["height"] - 140)
        for found, wanted in zip(picture.mean(output["x"] + patch[0], output["y"] + patch[1], 100, 100), plain.mean(*patch, 100, 100)):
            self.assertAlmostEqual(found, wanted, delta=2)

    def test_4_real_login_loads_the_ichor_splash(self):
        vm.ssh(f"mkdir -p $(dirname {TEST_DROPIN}) && printf '[Service]\\nEnvironment=QT_LOGGING_RULES=org.kde.plasma.ksplashqml.debug=true\\n' > {TEST_DROPIN}")
        self.addCleanup(lambda: vm.ssh(f"rm -f {TEST_DROPIN}; systemctl --user daemon-reload", check=False))
        vm.reboot()
        journal = guest("journalctl --user -b -u plasma-ksplash -o short-precise --no-pager")
        self.assertRegex(journal, r"Loading .*org\.ichor\.desktop/contents/splash/Splash\.qml")
        stages = [line for line in journal.splitlines() if "Loading stage" in line]
        self.assertGreaterEqual(len(stages), 5, journal)
        print("splash stage times:\n" + "\n".join(f"{CLOCK.search(line).group()} {line.split('Loading stage', 1)[1].strip()}" for line in stages))


class TrailingReliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_no_cores_and_no_qml_errors(self):
        cores = guest("sudo coredumpctl list --since today --no-legend 2>/dev/null")
        for crashed in ("sddm-greeter-qt6", "kscreenlocker_greet", "ksplashqml"):
            self.assertNotIn(crashed, cores, cores)
        logs = guest("sudo journalctl -b --no-pager -o cat; journalctl --user -b --no-pager -o cat")
        faults = [line for line in logs.splitlines() if any(path in line for path in OWN_PATHS) and QML_FAULT.search(line)]
        self.assertEqual(faults, [])

    def test_no_denials_since_boot(self):
        denials = guest("sudo ausearch -m avc -ts boot 2>/dev/null")
        for line in denials.splitlines():
            self.assertNotRegex(line, WATCHED_COMMS, line)

    def test_full_second_install_is_silent(self):
        history = "dnf history list 2>/dev/null | wc -l"
        before, since = guest(history), guest("date '+%Y-%m-%d %H:%M:%S'")
        second = run_install()
        self.assertEqual(exit_code(second), 0, second)
        self.assertRegex(second, r"ichor: system changed=0 ok=\d+")
        self.assertIn("ichor: session changed=0", second)
        self.assertEqual(guest(history), before)
        enabled = guest(f"sudo journalctl --since '{since}' --no-pager -o cat _COMM=sudo | grep -E 'COMMAND=.*systemctl +(--[a-z-]+ +)*(enable|disable)'")
        self.assertEqual(enabled, "")


if __name__ == "__main__":
    unittest.main()
