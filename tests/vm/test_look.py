import unittest

from tests.vm import vm
import json

from generate.chart import load_surface
from tests.vm.bench import USER_FONTCONFIG, exit_code, first_install, run_install

EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s "


def session(command):
    return vm.ssh(f"export $(systemctl --user show-environment | grep -E '^(DBUS_SESSION_BUS_ADDRESS|WAYLAND_DISPLAY|XDG_RUNTIME_DIR)='); {command}",
                  check=False).stdout.strip()


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_effects_loaded_and_stock_blur_gone(self):
        self.assertEqual(session(EFFECTS + "better_blur_dx"), "b true")
        self.assertEqual(session(EFFECTS + "kwin4_effect_shapecorners"), "b true")
        self.assertEqual(session(EFFECTS + "blur"), "b false")

    def test_blur_strength_noise_and_corner_radius_follow_the_geometry(self):
        geometry = load_surface("geometry")
        read = "kreadconfig6 --file kwinrc --group {} --key {}"
        self.assertEqual(session(read.format("Effect-better-blur-dx", "BlurStrength")), str(geometry["geometry.glass.better_blur_dx.strength"]))
        self.assertEqual(session(read.format("Effect-better-blur-dx", "NoiseStrength")), str(geometry["geometry.glass.better_blur_dx.noise"]))
        self.assertEqual(session(read.format("Round-Corners", "Size")), str(geometry["geometry.radius.window"]))

    def test_decoration_is_klassy(self):
        info = session("busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation")
        self.assertIn("org.kde.klassy", info)

    def test_widget_style_colours_and_icons(self):
        read = "kreadconfig6 --file kdeglobals --group {} --key {}"
        self.assertEqual(session(read.format("KDE", "widgetStyle")), "Darkly")
        self.assertEqual(session(read.format("General", "ColorScheme")), "Ichor")
        self.assertEqual(session(read.format("Colors:Selection", "BackgroundNormal")), "61,12,18")
        self.assertEqual(session(read.format("Icons", "Theme")), "Ichor")
        self.assertEqual(session("kreadconfig6 --file kcminputrc --group Mouse --key cursorTheme"), "Bibata-Modern-Classic")

    def test_app_tiles_resolve_and_nothing_else_is_captured(self):
        self.assertIn("/usr/local/share/icons/Ichor/apps/scalable/org.kde.dolphin.svg", session("kiconfinder6 org.kde.dolphin"))
        network = session("kiconfinder6 preferences-system-network")
        self.assertTrue(network, "preferences-system-network did not resolve")
        self.assertNotIn("/apps/scalable/", network)

    def test_kwin_cursor_is_the_charts_theme(self):
        info = session("busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation")
        self.assertIn("themeName: Bibata-Modern-Classic", info)
        self.assertIn("themeSize: 24", info)

    def test_an_app_running_before_install_follows_the_look(self):
        probe = json.loads(session("cat /tmp/ichor-probe.json"))
        self.assertEqual(probe, {"icons": "Ichor", "highlight": "#3d0c12"})

    def test_the_users_fontconfig_survives_and_ichor_rendering_applies(self):
        self.assertEqual(session("cat ~/.config/fontconfig/fonts.conf") + "\n", USER_FONTCONFIG)
        rendering = session("fc-match -v Geist | grep -E '^\\s+(hintstyle|rgba):'")
        self.assertRegex(rendering, r"hintstyle: 1\(i\)")
        self.assertRegex(rendering, r"rgba: 5\(i\)")

    def test_a_users_accent_colour_is_gone(self):
        self.assertEqual(session("kreadconfig6 --file kdeglobals --group General --key AccentColor"), "")

    def test_second_install_reapplies_nothing(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        self.assertIn("look already applied to this session", again)
        self.assertRegex(again, r"ichor: session changed=0")


if __name__ == "__main__":
    unittest.main()
