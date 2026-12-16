import configparser
import re
import tempfile
import unittest
from pathlib import Path

from generate import greeter, look, panorama, png, sddmtheme
from generate.chart import load_surface
from tests.unit.helpers import REPO

LOCK = load_surface("lock")
FACTS = "/etc/ichor/greeter-facts.conf"


class Theme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = Path(tempfile.mkdtemp()) / "ichor"
        sddmtheme.build(cls.theme)

    def qml(self):
        return {path.name: path.read_text() for path in self.theme.glob("*.qml")}

    def test_metadata_targets_qt6_and_main_qml(self):
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(self.theme / "metadata.desktop")
        section = parser["SddmGreeterTheme"]
        self.assertEqual({key: section[key] for key in ("Name", "Type", "MainScript", "ConfigFile", "Theme-Id", "Theme-API", "QtVersion")},
                         {"Name": "Ichor", "Type": "sddm-theme", "MainScript": "Main.qml", "ConfigFile": "theme.conf",
                          "Theme-Id": "ichor", "Theme-API": "2.0", "QtVersion": "6"})
        self.assertTrue((self.theme / "Main.qml").is_file())

    def test_theme_conf_names_the_bundled_panorama(self):
        self.assertEqual((self.theme / "theme.conf").read_text(), "[General]\nbackground=strata-pano.jpg\n")
        self.assertEqual((self.theme / "strata-pano.jpg").read_bytes(), panorama.PANORAMA.read_bytes())

    def test_theme_conf_user_links_the_boot_time_facts(self):
        self.assertEqual((self.theme / "theme.conf.user").readlink(), Path(FACTS))
        other = Path(tempfile.mkdtemp()) / "ichor"
        sddmtheme.build(other, "/run/ichor/facts.conf")
        self.assertEqual((other / "theme.conf.user").readlink(), Path("/run/ichor/facts.conf"))

    def test_dropin_selects_ichor_and_the_03b_cursor(self):
        mouse = {row.key: row.value for row in look.settings() if (row.file, row.group) == ("kcminputrc", "Mouse")}
        self.assertEqual(sddmtheme.dropin(),
                         f"[Theme]\nCurrent=ichor\nCursorTheme={mouse['cursorTheme']}\nCursorSize={mouse['cursorSize']}\n")
        self.assertEqual((mouse["cursorTheme"], mouse["cursorSize"]), ("Bibata-Modern-Classic", "24"))

    def test_facts_unit_runs_before_the_display_manager(self):
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read_string(sddmtheme.facts_unit())
        self.assertEqual(dict(parser["Unit"]), {"Description": "Ichor login screen facts", "Before": "display-manager.service"})
        self.assertEqual(dict(parser["Service"]), {"Type": "oneshot", "ExecStart": "/usr/local/libexec/ichor-greeter-facts"})
        self.assertEqual(dict(parser["Install"]), {"WantedBy": "display-manager.service"})

    def test_qmldir_lists_the_singleton_and_every_type(self):
        listed = (self.theme / "qmldir").read_text().splitlines()
        self.assertEqual(listed[0], "singleton Metrics 1.0 Metrics.qml")
        types = {path.stem for path in self.theme.glob("*.qml")} - {"Main", "Metrics"}
        self.assertEqual({line.split()[0] for line in listed[1:]}, types)
        self.assertGreaterEqual(types, {"Backdrop", "GlassPill", "CssText", "Shake"})

    def test_qml_uses_only_metrics_the_theme_defines(self):
        defined = set(re.findall(r"readonly property \w+ (\w+):", (self.theme / "Metrics.qml").read_text()))
        for name, text in self.qml().items():
            if name != "Metrics.qml":
                self.assertLessEqual(set(re.findall(r"\bMetrics\.(\w+)", text)), defined, name)

    def test_metrics_singleton_comes_from_the_login_metrics(self):
        text = (self.theme / "Metrics.qml").read_text()
        self.assertIn("pragma Singleton", text)
        self.assertEqual(set(re.findall(r"readonly property \w+ (\w+):", text)), set(greeter.login_metrics()))

    def test_every_asset_the_qml_names_ships_or_is_the_rendered_grain(self):
        named = {match for text in self.qml().values() for match in re.findall(r'"((?:glyphs|images|faces)/[^"]+)"', text)}
        missing = {path for path in named if not (self.theme / path).exists()}
        self.assertEqual(missing, {"images/grain.png"})
        self.assertTrue((self.theme / "images" / "grain.svg").is_file())

    def test_the_login_glyph_is_baked_in_the_chart_colour(self):
        self.assertIn(f'stroke="{LOCK["lock.login.field.submit.color.ivory"]}"', (self.theme / "glyphs" / "chev.svg").read_text())

    def test_the_login_glyphs_are_baked_in_the_colour_of_their_place(self):
        fog, bone = LOCK["lock.login.session_item.color.fog"], LOCK["lock.login.corner_right.button.color.bone"]
        for name, colour in {"user": fog, "grid": fog, "chevd": fog, "mark": LOCK["lock.login.corner_left.color.fog"],
                             "moon": bone, "restart": bone, "power": bone}.items():
            self.assertIn(f'stroke="{colour}"', (self.theme / "glyphs" / f"{name}.svg").read_text(), name)

    def test_the_avatar_shadow_ships_as_a_png_the_qml_can_place(self):
        width, height, _ = png.decode((self.theme / "images" / "avatar-shadow.png").read_bytes())
        metrics = greeter.login_metrics()
        size = metrics["avatarSize"]
        self.assertGreater(width, size + 2 * metrics["avatarShadowLeft"] - 1)
        self.assertGreater(height, size + metrics["avatarShadowTop"])

    def test_the_default_face_is_the_user_glyph_at_the_chart_stroke(self):
        face = (self.theme / "faces" / ".face.icon").read_text()
        self.assertIn(f'stroke-width="{LOCK["lock.login.avatar.icon_stroke"]}"', face)
        self.assertIn(f'stroke="{LOCK["lock.login.avatar.icon_color.bone"]}"', face)

    def test_a_rebuild_replaces_what_was_there(self):
        target = Path(tempfile.mkdtemp()) / "ichor"
        (target / "stale").mkdir(parents=True)
        sddmtheme.build(target)
        self.assertFalse((target / "stale").exists())
        self.assertTrue((target / "theme.conf.user").is_symlink())


class Cli(unittest.TestCase):
    def test_commands_print_what_the_functions_return(self):
        import subprocess
        import sys
        for flag, expected in (("--dropin", sddmtheme.dropin()), ("--facts-unit", sddmtheme.facts_unit())):
            result = subprocess.run([sys.executable, "-m", "generate.sddmtheme", flag], cwd=REPO, capture_output=True, text=True, timeout=60)
            self.assertEqual((result.returncode, result.stdout), (0, expected), result.stderr)


if __name__ == "__main__":
    unittest.main()
