import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from generate import bar, plasmoids
from tests.unit.helpers import REPO, run_install
from tests.unit.test_bar import constants
from tests.unit.test_kconfig import FAKE

IMPORT = re.compile(r'^import\s+"([^"]+)"', re.M)
CONSTANT = re.compile(r"\bIchor((?:\.\w+)+)")


def build(target=None):
    target = target or Path(tempfile.mkdtemp())
    plasmoids.build_all(target)
    return target


def tree(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def qml_files(root):
    return sorted(root.rglob("*.qml"))


class Packages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = build()

    def test_own_plasmoids_have_ids_and_no_tray_category(self):
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), sorted([bar.PAGER, bar.CLOCK, bar.VITALS]))
        for package in self.root.iterdir():
            metadata = json.loads((package / "metadata.json").read_text())
            self.assertEqual(metadata["KPlugin"]["Id"], package.name)
            self.assertEqual(metadata["KPackageStructure"], "Plasma/Applet")
            self.assertEqual(metadata["X-Plasma-API-Minimum-Version"], "6.0")
            self.assertNotIn("X-Plasma-NotificationAreaCategory", json.dumps(metadata))

    def test_each_plasmoid_carries_the_spec_constants(self):
        for package in self.root.iterdir():
            self.assertEqual((package / "contents/code/ichor.js").read_text(), bar.qml_constants())

    def test_glyphs_are_the_chart_exports(self):
        for name, glyphs in plasmoids.OWN.items():
            icons = self.root / plasmoids.plugin_id(name) / "contents/icons"
            self.assertEqual(sorted(path.stem for path in icons.glob("*.svg")), sorted(glyphs))
            for glyph in glyphs:
                self.assertEqual((icons / f"{glyph}.svg").read_bytes(), (REPO / "icons/ichor/symbolic" / f"{glyph}.svg").read_bytes())

    def test_leading_gap_is_an_int_in_general_defaulting_to_zero(self):
        for package in self.root.iterdir():
            schema = ElementTree.parse(package / "contents/config/main.xml").getroot()
            namespace = {"k": "http://www.kde.org/standards/kcfg/1.0"}
            entry = schema.find("k:group[@name='General']/k:entry[@name='leadingGap']", namespace)
            self.assertEqual((entry.get("type"), entry.find("k:default", namespace).text), ("Int", "0"))

    def test_qml_relative_imports_resolve(self):
        for file in qml_files(self.root):
            for relative in IMPORT.findall(file.read_text()):
                self.assertTrue((file.parent / relative).is_file(), f"{file.relative_to(self.root)} imports {relative}")

    def test_qml_only_reads_constants_that_exist(self):
        for file in qml_files(self.root):
            for path in CONSTANT.findall(file.read_text()):
                found = constants()
                for step in path[1:].split("."):
                    self.assertIn(step, found, f"{file.name}: Ichor{path}")
                    found = found[step]
                    if not isinstance(found, dict):
                        break

    def test_pager_and_clock_read_the_leading_gap(self):
        for name in (bar.PAGER, bar.CLOCK, bar.VITALS):
            self.assertIn("Plasmoid.configuration.leadingGap", (self.root / name / "contents/ui/main.qml").read_text())

    def test_the_shared_glyph_component_is_copied_into_every_plasmoid(self):
        self.assertEqual((self.root / bar.PAGER / "contents/ui/IchorGlyph.qml").read_bytes(),
                         (REPO / "plasmoids/common/IchorGlyph.qml").read_bytes())


class Vitals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = build() / bar.VITALS
        cls.main = (cls.package / "contents/ui/main.qml").read_text()
        cls.readout = (cls.package / "contents/code/readout.js").read_text()

    def test_vitals_thresholds_are_per_element(self):
        icon = re.search(r"readonly property color tint:.*?(?=\n\n)", self.main, re.S).group(0)
        self.assertIn("Ichor.vitals.warmFrom, Ichor.vitals.hotFrom", icon)
        self.assertIn("Ichor.vitals.threadWarmFrom, Ichor.vitals.threadHotFrom", self.main)
        meter = re.search(r"component Meter:.*?\n    }\n", self.main, re.S).group(0)
        self.assertIn("Ichor.vitals.meterWarmFrom, Ichor.vitals.meterHotFrom", meter)
        self.assertEqual(re.findall(r"Ichor\.vitals\.(\w*(?:Warm|Hot)From)", self.main).count("meterHotFrom"), 2)
        for element, others in ((icon, ("threadWarmFrom", "meterWarmFrom")), (meter, ("warmFrom", "threadWarmFrom"))):
            for other in others:
                self.assertNotRegex(element, rf"vitals\.{other}\b")

    def test_a_hot_meter_turns_the_icon_arterial(self):
        self.assertRegex(self.main, r"anyMeterHot: \[number\(memory\), number\(gpu\), number\(temperature\), number\(disk\)\]\s+\.some\(value => value > Ichor\.vitals\.meterHotFrom\)")
        self.assertIn("anyMeterHot ? Ichor.vitals.colourHot", self.main)

    def test_thresholds_are_exclusive_as_the_chart_draws_them(self):
        self.assertIn("value > hotFrom ? hot : value > warmFrom ? warm : low", self.readout)

    def test_the_card_reads_the_sensors_the_plan_names(self):
        for sensor in ("cpu/all/usage", "memory/physical/usedPercent", "gpu/all/usage", "cpu/all/averageTemperature",
                       "disk/all/usedPercent", "network/all/download", "network/all/upload", '"cpu/cpu" + thread.index + "/usage"'):
            self.assertIn(sensor, self.main)
        self.assertIn('enabledAttributes: ["name", "usage", "memory"]', self.main)

    def test_clicks_open_the_monitor_and_btop(self):
        self.assertIn('mouse.button === Qt.MiddleButton ? "ghostty -e btop" : "plasma-systemmonitor"', self.main)
        self.assertIn('engine: "executable"', self.main)

    def test_the_card_opens_after_the_delay_and_fades_on_leave(self):
        self.assertIn("interval: Ichor.vitals.hoverDelay", self.main)
        self.assertIn("duration: Ichor.vitals.leaveFade", self.main)
        self.assertIn('property: "opacity"', self.main)

    def test_the_icon_ships_the_card_glyphs(self):
        shipped = sorted(path.stem for path in (self.package / "contents/icons").glob("*.svg"))
        self.assertEqual(shipped, sorted(bar.vitals_glyphs()))


class Build(unittest.TestCase):
    def test_build_is_deterministic(self):
        first, second = build(), build()
        self.assertEqual(tree(first), tree(second))
        build(first)
        self.assertEqual(tree(first), tree(second))

    def test_a_rebuild_replaces_a_stale_package(self):
        target = build()
        stale = target / bar.PAGER / "contents/ui/stale.qml"
        stale.write_text("")
        build(target)
        self.assertFalse(stale.exists())


class Boxes(unittest.TestCase):
    def test_chart_boxes_follow_the_measured_launcher_width(self):
        narrow, wide = bar.chart_boxes(1920, True, 17), bar.chart_boxes(1920, True, 25)
        self.assertEqual(wide["pager"][0] - narrow["pager"][0], 8)
        self.assertEqual(wide["pager"][1] - wide["pager"][0], narrow["pager"][1] - narrow["pager"][0])
        self.assertEqual(bar.chart_boxes(1920, False, 25)["pager"][0], bar.chart_boxes(1920, False, 17)["pager"][0])


class SystemStep(unittest.TestCase):
    def setUp(self):
        self.fakes = Path(tempfile.mkdtemp())
        for tool in ("kreadconfig6", "kwriteconfig6"):
            (self.fakes / tool).write_text(FAKE.format(python=sys.executable))
        (self.fakes / "rpm").write_text("#!/bin/sh\nexit 0\n")
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.home = Path(tempfile.mkdtemp())

    def run_step(self):
        step = (REPO / "steps/system/40-bar.sh").read_text()
        return run_install("--system", steps={"system/40-bar.sh": step}, env={
            "HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_DATA_HOME": str(self.home / ".local/share"),
            "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes)})

    def test_places_the_plasmoids_stamps_them_and_leaves_the_launcher_alone(self):
        launcher = self.home / ".local/share/plasma/plasmoids/org.ichor.launcher/metadata.json"
        launcher.parent.mkdir(parents=True)
        launcher.write_text("{}")
        first, second = self.run_step(), self.run_step()
        self.assertEqual((first.returncode, second.returncode), (0, 0), first.stderr + second.stderr)
        for name in (bar.PAGER, bar.CLOCK, bar.VITALS):
            self.assertTrue((self.home / ".local/share/plasma/plasmoids" / name / "metadata.json").is_file())
        self.assertEqual(launcher.read_text(), "{}")
        self.assertRegex((self.home / ".local/state/ichor/bar.wanted").read_text(), r"^[0-9a-f]{64}\n$")
        self.assertIn("ichor: system changed=0", second.stdout)
        self.assertNotIn("ichor: system changed=0", first.stdout)


if __name__ == "__main__":
    unittest.main()
