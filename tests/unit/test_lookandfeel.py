import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import greeter, look, lookandfeel, plasmastyle
from generate.chart import load_surface
from tests.unit.helpers import REPO
from tests.unit.test_lockscreen_step import tree

LOCK = load_surface("lock")


def parse_defaults(text):
    found = {}
    for block in text.strip().split("\n\n"):
        header, *lines = block.splitlines()
        file, group = re.fullmatch(r"\[(.+?)\]\[(.+)\]", header).groups()
        found.update({(file, group, line.split("=", 1)[0]): line.split("=", 1)[1] for line in lines})
    return found


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = Path(tempfile.mkdtemp()) / lookandfeel.PACKAGE_ID
        lookandfeel.build(cls.package)
        cls.splash = cls.package / "contents" / "splash"

    def test_metadata_is_a_look_and_feel_package(self):
        self.assertEqual(json.loads((self.package / "metadata.json").read_text()),
                         {"KPackageStructure": "Plasma/LookAndFeel", "KPlugin": {"Id": "org.ichor.desktop", "Name": "Ichor"},
                          "X-Plasma-APIVersion": "2"})

    def test_package_ships_the_splash_and_its_defaults_only(self):
        self.assertEqual(sorted(path.name for path in self.package.iterdir()), ["contents", "metadata.json"])
        self.assertEqual(sorted(path.name for path in (self.package / "contents").iterdir()), ["defaults", "splash"])
        self.assertEqual(sorted(path.name for path in self.splash.iterdir()), ["Metrics.qml", "Splash.qml", "images", "qmldir"])

    def test_splash_fill_reaches_full_before_stage_six(self):
        self.assertIn("Math.min(stage, 5) / 5", (self.splash / "Splash.qml").read_text())
        self.assertEqual(lookandfeel.splash_metrics()["hairlineWidth"], 160)

    def test_metrics_follow_the_chart_splash(self):
        self.assertEqual(lookandfeel.splash_metrics(), {
            "background": "#060506", "markSize": 64, "markTop": 130, "hairlineWidth": 160, "hairlineHeight": 2, "hairlineRadius": 1,
            "hairlineMarginTop": 34, "track": "#1a171b", "fill": "#d42a35", "fadeMs": 300, "grainOpacity": 0.07})

    def test_qml_uses_only_metrics_the_package_defines(self):
        defined = set(re.findall(r"readonly property \w+ (\w+):", (self.splash / "Metrics.qml").read_text()))
        self.assertEqual(defined, set(lookandfeel.splash_metrics()))
        self.assertLessEqual(set(re.findall(r"\bMetrics\.(\w+)", (self.splash / "Splash.qml").read_text())), defined)

    def test_the_qml_names_only_images_that_ship_or_the_rendered_grain(self):
        named = set(re.findall(r'"(images/[^"]+)"', (self.splash / "Splash.qml").read_text()))
        missing = {path for path in named if not (self.splash / path).exists()}
        self.assertEqual(missing, {"images/grain.png"})
        self.assertTrue((self.splash / "images" / "grain.svg").is_file())

    def test_qmldir_declares_only_the_metrics_singleton(self):
        self.assertEqual((self.splash / "qmldir").read_text(), "singleton Metrics 1.0 Metrics.qml\n")

    def test_the_mark_is_baked_in_bone_with_the_chart_stroke_and_bead(self):
        svg = (self.splash / "images" / "mark.svg").read_text()
        self.assertIn(f'stroke="{LOCK["lock.splash.mark.color.bone"]}"', svg)
        self.assertIn('stroke-width="1.1"', svg)
        self.assertIn(f'fill="{LOCK["lock.splash.mark.bead_color"]}"', svg)
        self.assertEqual(svg, greeter.glyph("mark", LOCK["lock.splash.mark.color.bone"], 1.1))

    def test_defaults_mirror_the_other_plans_rows(self):
        found = parse_defaults((self.package / "contents" / "defaults").read_text())
        rows = {(row.file, row.group, row.key): row.value for row in [*look.settings(), *plasmastyle.settings()]}
        self.assertEqual(set(found), set(lookandfeel.DEFAULT_SLOTS))
        for slot, value in found.items():
            if slot == ("kdeglobals", "General", "ColorScheme"):
                self.assertEqual(value, re.search(r"\[General\]\nColorScheme=(.+)", look.colors()).group(1))
            elif slot == ("ksplashrc", "KSplash", "Theme"):
                self.assertEqual(value, lookandfeel.PACKAGE_ID)
            else:
                self.assertEqual(value, rows[slot], slot)

    def test_defaults_use_the_stock_header_format_and_group_the_decoration_keys(self):
        text = (self.package / "contents" / "defaults").read_text()
        self.assertTrue(text.startswith("[kdeglobals][KDE]\nwidgetStyle=Darkly\n\n"))
        self.assertIn("[kwinrc][org.kde.kdecoration2]\nlibrary=org.kde.klassy\ntheme=Klassy\n", text)

    def test_a_rebuild_is_byte_identical_and_replaces_what_was_there(self):
        other = Path(tempfile.mkdtemp()) / lookandfeel.PACKAGE_ID
        (other / "stale").mkdir(parents=True)
        lookandfeel.build(other)
        self.assertFalse((other / "stale").exists())
        self.assertEqual(tree(other), tree(self.package))


class Effect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effect = Path(tempfile.mkdtemp()) / lookandfeel.EFFECT_ID
        lookandfeel.login_effect(cls.effect)
        cls.script = (cls.effect / "contents" / "code" / "main.js").read_text()

    def test_fade_is_the_charts_300_ms_and_unscaled(self):
        self.assertEqual(LOCK["lock.splash.fade_duration"], 300)
        self.assertIn("duration: 300,", self.script)
        self.assertNotIn("animationTime(", self.script)
        self.assertNotIn(lookandfeel.FADE_TOKEN, self.script)

    def test_the_effect_fades_only_the_splash_window_when_it_closes(self):
        self.assertIn('window.windowClass === "ksplashqml ksplashqml"', self.script)
        self.assertIn("effects.windowClosed.connect(", self.script)
        self.assertIn("type: Effect.Opacity", self.script)

    def test_metadata_is_a_disabled_by_default_javascript_effect(self):
        metadata = json.loads((self.effect / "metadata.json").read_text())
        self.assertEqual(metadata["KPackageStructure"], "KWin/Effect")
        self.assertEqual(metadata["X-Plasma-API"], "javascript")
        self.assertEqual(metadata["KPlugin"]["Id"], "ichor_login")
        self.assertIs(metadata["KPlugin"]["EnabledByDefault"], False)
        self.assertNotIn("X-KDE-ConfigModule", metadata)

    def test_the_package_holds_the_manifest_and_the_script(self):
        self.assertEqual(sorted(tree(self.effect)), ["contents/code/main.js", "metadata.json"])


class Settings(unittest.TestCase):
    def test_settings_select_the_package_and_swap_the_effect(self):
        rows = [(row.file, row.group, row.key, row.value) for row in lookandfeel.settings()]
        self.assertEqual(rows, [("ksplashrc", "KSplash", "Engine", "KSplashQML"), ("ksplashrc", "KSplash", "Theme", "org.ichor.desktop"),
                                ("kwinrc", "Plugins", "loginEnabled", "false"), ("kwinrc", "Plugins", "ichor_loginEnabled", "true")])

    def test_the_command_line_builds_both_packages_and_prints_the_settings(self):
        work = Path(tempfile.mkdtemp())
        for flag, name in (("--build", lookandfeel.PACKAGE_ID), ("--login-effect", lookandfeel.EFFECT_ID)):
            run = subprocess.run([sys.executable, "-m", "generate.lookandfeel", flag, str(work / name)], cwd=REPO,
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
        expected = Path(tempfile.mkdtemp())
        lookandfeel.build(expected / lookandfeel.PACKAGE_ID)
        lookandfeel.login_effect(expected / lookandfeel.EFFECT_ID)
        self.assertEqual(tree(work), tree(expected))
        printed = subprocess.run([sys.executable, "-m", "generate.lookandfeel", "--settings"], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(printed.stdout.splitlines()[3], "kwinrc\tPlugins\tichor_loginEnabled\ttrue")


if __name__ == "__main__":
    unittest.main()
