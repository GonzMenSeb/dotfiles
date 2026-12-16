import functools
import json
import unittest

from generate import plasmastyle
from generate.chart import load_surface
from generate.look import channels, palette
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install

THEME_DIR = f"/usr/local/share/plasma/desktoptheme/{plasmastyle.THEME}"
ICHOR_SYMBOLIC = "/usr/local/share/icons/Ichor/symbolic/"
PING = "busctl --user call org.kde.plasmashell /PlasmaShell org.freedesktop.DBus.Peer Ping"
NIGHT_LIGHT = "busctl --user get-property org.kde.KWin /org/kde/KWin/NightLight org.kde.KWin.NightLight"
GREEN = (0, 255, 0)
SHEET_NAMES = ("ichor-bell", "ichor-mic-off", "start-here-kde", "com.spotify.Client")
NOTIFY = load_surface("notify")
TRAY = load_surface("tray")
NIGHT_COLOR_MODES = {"after sunset": "DarkLight"}


def config(file, group, key):
    groups = " ".join(f"--group '{part}'" for part in group.split("/"))
    return vm.in_session(f"kreadconfig6 --file {file} {groups} --key {key}")


def read(setting):
    return config(setting.file, setting.group, setting.key)


def colour(name):
    return tuple(channels(palette()[name])[0])


def within(found, wanted, tolerance):
    return all(abs(a - b) <= tolerance for a, b in zip(found, wanted))


@functools.cache
def green_sheet():
    names = " ".join(SHEET_NAMES)
    vm.ssh(f"{vm.SESSION_ENV} cd ~/dotfiles && python3 -m tests.vm.iconsheet --text '#00ff00' "
           f"--report /tmp/ichor-iconsheet.json {names}")
    return json.loads(vm.ssh("cat /tmp/ichor-iconsheet.json").stdout)


def plasmashell_answers():
    return vm.ssh(f"{vm.SESSION_ENV} {PING}", check=False).returncode == 0


class Style(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_plasma_style_is_ichor_system_wide(self):
        self.assertEqual(vm.in_session("kreadconfig6 --file plasmarc --group Theme --key name"), plasmastyle.THEME)
        self.assertEqual(vm.ssh(f"test -f {THEME_DIR}/metadata.json", check=False).returncode, 0)
        self.assertIn(f"* {plasmastyle.THEME}", vm.in_session("plasma-apply-desktoptheme --list-themes"))

    def test_notification_and_osd_keys(self):
        for setting in plasmastyle.settings():
            if setting.file == "plasmanotifyrc" or setting.group == "OSD":
                self.assertEqual(read(setting), setting.value, setting)

    def test_toasts_time_out_as_the_chart_says_in_the_chart_corner(self):
        self.assertLessEqual({"notify.toast.first_top", "notify.toast.right_margin"}, NOTIFY.keys())
        self.assertEqual(config("plasmanotifyrc", "Notifications", "PopupPosition"), "TopRight")
        self.assertEqual(config("plasmanotifyrc", "Notifications", "PopupTimeout"), str(NOTIFY["notify.toast.timeout"] * 1000))

    def test_night_color_follows_the_power_popup(self):
        on = str(TRAY["tray.power.night_light.state_default"] == "on").lower()
        wanted = {"Active": on, "Mode": NIGHT_COLOR_MODES[TRAY["tray.power.night_light.schedule"]],
                  "NightTemperature": str(TRAY["tray.power.night_light.temperature"])}
        for key, value in wanted.items():
            self.assertEqual(config("kwinrc", "NightColor", key), value, key)
        self.assertEqual(vm.in_session(f"{NIGHT_LIGHT} enabled"), f"b {on}")

    def test_power_actions_mark_and_osd_icons_are_ichor(self):
        for name in ("start-here-kde-symbolic", "system-shutdown", "system-reboot", "system-suspend", "system-lock-screen",
                     "system-log-out", "audio-volume-low", "audio-volume-high-symbolic", "keyboard-layout",
                     "video-display-brightness"):
            self.assertTrue(vm.in_session(f"kiconfinder6 {name}").startswith(ICHOR_SYMBOLIC), name)

    def test_uncharted_icons_stay_papirus(self):
        for name in ("system-suspend-hibernate", "preferences-system-network", "network-wireless-signal-good-symbolic"):
            found = vm.in_session(f"kiconfinder6 {name}")
            self.assertTrue(found, f"{name} did not resolve")
            self.assertNotIn("Ichor/symbolic/", found, name)

    def test_glyphs_follow_the_palette(self):
        top = green_sheet()["ichor-bell"][0]
        self.assertTrue(within(top[:3], GREEN, 8), top)

    def test_state_colours_are_drawn_in(self):
        sheet = green_sheet()
        top = sheet["ichor-mic-off"][0]
        self.assertTrue(within(top[:3], colour("fog"), 8), top)
        self.assertTrue(any(within(found[:3], colour("art"), 10) for found in sheet["start-here-kde"]), sheet["start-here-kde"][:8])

    def test_app_tiles_still_render_through_the_recolouring_path(self):
        tile = green_sheet()["com.spotify.Client"]
        self.assertTrue(any(within(found[:3], colour("art"), 10) for found in tile), tile[:8])

    def test_second_install_keeps_plasmashell(self):
        before = vm.ssh("pgrep -x plasmashell").stdout.split()
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        self.assertIn("plasma style already applied to this session", again)
        self.assertIn("ichor: session changed=0", again)
        self.assertEqual(vm.ssh("pgrep -x plasmashell").stdout.split(), before)

    def test_changed_style_is_reapplied_once(self):
        vm.ssh("rm ~/.local/state/ichor/style.applied")
        reapplied = run_install()
        self.assertEqual(exit_code(reapplied), 0, reapplied)
        self.assertIn("changed  plasma style applied to this session", reapplied)
        self.assertTrue(vm.wait_until(plasmashell_answers, 30), "plasmashell is not back on D-Bus")
        self.assertEqual(vm.in_session("kreadconfig6 --file plasmarc --group Theme --key name"), plasmastyle.THEME)
        settled = run_install()
        self.assertEqual(exit_code(settled), 0, settled)
        self.assertIn("ichor: session changed=0", settled)


if __name__ == "__main__":
    unittest.main()
