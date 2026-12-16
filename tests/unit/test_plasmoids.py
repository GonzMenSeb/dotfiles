import configparser
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from generate import bar, plasmoids
from generate.look import Setting
from generate.release import tested_kwin
from tests.unit.helpers import REPO, run_install
from tests.unit.test_bar import constants
from tests.unit.test_kconfig import FAKE

IMPORT = re.compile(r'^import\s+"([^"]+)"', re.M)
CONSTANT = re.compile(r"\bIchor((?:\.\w+)+)")


def build(target=None):
    target = target or Path(tempfile.mkdtemp())
    plasmoids.build_all(target)
    return target


def pinned(source):
    row = next(line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines() if line.startswith(source + "\t"))
    version, url, sha = row[1:]
    cache = Path(os.environ.get("ICHOR_CACHE") or Path.home() / ".cache/ichor")
    path = cache / "downloads" / f"{source}-{version}" / url.rsplit("/", 1)[1]
    return path if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == sha else None


def pinned_tarballs():
    found = {name: pinned(fork.source) for name, fork in plasmoids.FORKS.items()}
    return found if all(found.values()) else None


def fake_tarball(files, directory="applet"):
    path = Path(tempfile.mkdtemp()) / "demo-6.8.4.tar.xz"
    with tarfile.open(path, "w:xz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"demo-6.8.4/{directory}/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


STOCK_METADATA = json.dumps({
    "KPlugin": {"Name": "Networks", "Name[de]": "Netzwerke", "Icon": "network"},
    "X-Plasma-NotificationAreaCategory": "Hardware",
    "X-Plasma-DBusActivationService": "org.kde.Solid.PowerManagement",
    "X-Plasma-Provides": ["org.kde.plasma.powermanagement"],
})
STOCK_CONFIG = """<?xml version="1.0" encoding="UTF-8"?>
<kcfg xmlns="http://www.kde.org/standards/kcfg/1.0">
  <kcfgfile name=""/>

  <group name="General">
    <entry name="currentTab" type="String">
      <default>devices</default>
    </entry>
  </group>
</kcfg>
"""


def tree(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def qml_files(root):
    return sorted(root.rglob("*.qml"))


class PackageChecks:
    def test_packages_have_ids_and_no_tray_category(self):
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), sorted(self.expected))
        for package in self.root.iterdir():
            metadata = json.loads((package / "metadata.json").read_text())
            self.assertEqual(metadata["KPlugin"]["Id"], package.name)
            self.assertEqual(metadata["KPackageStructure"], "Plasma/Applet")
            self.assertEqual(metadata["X-Plasma-API-Minimum-Version"], "6.0")
            self.assertNotIn("X-Plasma-NotificationAreaCategory", json.dumps(metadata))

    def test_each_plasmoid_carries_the_spec_constants(self):
        for package in self.root.iterdir():
            self.assertEqual((package / "contents/code/ichor.js").read_text(), bar.qml_constants())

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

    def test_the_shared_glyph_component_is_copied_into_every_plasmoid(self):
        for package in self.root.iterdir():
            self.assertEqual((package / "contents/ui/IchorGlyph.qml").read_bytes(),
                             (REPO / "plasmoids/common/IchorGlyph.qml").read_bytes())

    def test_a_build_leaves_no_patch_residue(self):
        self.assertEqual([path.name for path in self.root.rglob("*") if path.suffix in (".orig", ".rej")], [])


class Packages(PackageChecks, unittest.TestCase):
    expected = [plasmoids.plugin_id(name) for name in plasmoids.OWN]

    @classmethod
    def setUpClass(cls):
        cls.root = build()

    def test_glyphs_are_the_chart_exports(self):
        for name, glyphs in plasmoids.OWN.items():
            icons = self.root / plasmoids.plugin_id(name) / "contents/icons"
            self.assertEqual(sorted(path.stem for path in icons.glob("*.svg")), sorted(glyphs))
            for glyph in glyphs:
                self.assertEqual((icons / f"{glyph}.svg").read_bytes(), (REPO / "icons/ichor/symbolic" / f"{glyph}.svg").read_bytes())

    def test_pager_and_clock_read_the_leading_gap(self):
        for name in (bar.PAGER, bar.CLOCK, bar.VITALS):
            self.assertIn("Plasmoid.configuration.leadingGap", (self.root / name / "contents/ui/main.qml").read_text())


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


@unittest.skipUnless(pinned_tarballs(), "the pinned plasma sources are not in ichor_cache")
class Forks(PackageChecks, unittest.TestCase):
    expected = [plasmoids.plugin_id(name) for name in plasmoids.OWN] + [fork.plugin for fork in plasmoids.FORKS.values()]

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        plasmoids.build_all(cls.root, pinned_tarballs())

    def source(self, name, relative="main.qml"):
        return (self.root / plasmoids.FORKS[name].plugin / "contents/ui" / relative).read_text()

    def test_fork_patches_apply_to_the_pinned_sources(self):
        again = Path(tempfile.mkdtemp())
        plasmoids.build_all(again, pinned_tarballs())
        self.assertEqual(tree(self.root), tree(again))

    def test_wrapper_metadata_has_no_notification_area_category(self):
        for fork in plasmoids.FORKS.values():
            text = (self.root / fork.plugin / "metadata.json").read_text()
            for key in plasmoids.DROPPED_METADATA:
                self.assertNotIn(key, text)

    def test_volume_fork_creates_one_microphone_indicator(self):
        self.assertEqual(self.source("volume").count("MicrophoneIndicator.init()"), 1)

    def test_every_wrapper_compact_representation_is_the_ichor_glyph(self):
        for name, owner in (("network", "main.qml"), ("volume", "main.qml"), ("power", "CompactRepresentation.qml")):
            text = self.source(name, owner)
            self.assertIn("IchorGlyph {", text)
            self.assertIn("Layout.maximumWidth: glyph.implicitWidth", text)
        for name in plasmoids.FORKS:
            self.assertIn("Plasmoid.status: PlasmaCore.Types.ActiveStatus", self.source(name))

    def test_wrapper_glyph_names_come_from_the_tray_icon_table(self):
        self.assertIn("Ichor.trayIcons.network", self.source("network"))
        self.assertIn("Ichor.trayIcons.audio", self.source("volume"))
        self.assertIn("Ichor.trayIcons.power", self.source("power", "CompactRepresentation.qml"))

    def test_the_stock_popups_are_untouched(self):
        for name in plasmoids.FORKS:
            self.assertIn("fullRepresentation:", self.source(name))


BELL = REPO / "packages/ichor-notifications"
BELL_PATCHES = ("ichor-standalone.patch", "ichor-plugin-id.patch", "ichor-compact.patch")
BELL_SOURCES = {"IchorGlyph.qml": "ui", "ichor.js": "code", "main.xml": "."}


def bell_tree(tarball):
    root = Path(tempfile.mkdtemp())
    with tarfile.open(tarball) as archive:
        top = archive.getmembers()[0].name.split("/")[0]
        prefix = f"{top}/applets/notifications/"
        for member in archive.getmembers():
            if member.isfile() and member.name.startswith(prefix):
                target = root / member.name.removeprefix(f"{top}/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
    applet = root / "applets/notifications"
    for name, directory in BELL_SOURCES.items():
        (applet / directory).mkdir(exist_ok=True)
        shutil.copy(BELL / name, applet / directory / name)
    for patch in BELL_PATCHES:
        subprocess.run(["patch", "-p1", "--forward", "--batch", "--no-backup-if-mismatch", "-s", "-i", str(BELL / patch)], cwd=root, check=True)
    return applet


@unittest.skipUnless(pinned("ichor-notifications-source"), "the pinned plasma-workspace source is not in ichor_cache")
class Bell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.applet = bell_tree(pinned("ichor-notifications-source"))

    def read(self, relative):
        return (self.applet / relative).read_text()

    def test_the_bell_is_a_plugin_of_its_own(self):
        metadata = json.loads(self.read("metadata.json"))
        self.assertEqual(metadata["KPlugin"]["Id"], bar.WRAPPERS["notifications"])
        for key in plasmoids.DROPPED_METADATA:
            self.assertNotIn(key, json.dumps(metadata))
        cmake = self.read("CMakeLists.txt")
        self.assertIn(f"plasma_add_applet({bar.WRAPPERS['notifications']} ", cmake)
        stock = [line for line in cmake.splitlines() if "org.kde.plasma.notifications" in line]
        self.assertEqual(len(stock), 2)
        for line in stock:
            self.assertRegex(line, "TRANSLATION_DOMAIN|CATEGORY_NAME")

    def test_no_qml_imports_the_stock_module(self):
        for file in qml_files(self.applet):
            self.assertNotIn("plasma.applet.org.kde.plasma.notifications", file.read_text(), file.name)

    def test_the_glyph_and_the_constants_resolve_where_they_are_packaged(self):
        for file in qml_files(self.applet):
            for relative in IMPORT.findall(file.read_text()):
                self.assertTrue((file.parent / relative).exists(), f"{file.name} imports {relative}")

    def test_the_standalone_project_wraps_the_applet(self):
        self.assertIn("add_subdirectory(..", self.read("ichor/CMakeLists.txt"))

    def test_the_compact_representation_is_the_ichor_glyph_with_the_tray_names(self):
        compact = self.read("CompactRepresentation.qml")
        self.assertIn("IchorGlyph {", compact)
        self.assertIn("badge: compactRoot.unreadCount > 0", compact)
        self.assertIn("Ichor.trayIcons.notifications", compact)
        for state in ("idle", "unread", "dnd"):
            self.assertIn(f"icons.{state}", compact)
            self.assertIn(state, bar.TRAY_ICONS["notifications"])
        self.assertIn("Plasmoid.status: PlasmaCore.Types.ActiveStatus", self.read("main.qml"))


class ForkLayout(unittest.TestCase):
    def lay_out(self, files=None, name="network"):
        destination = Path(tempfile.mkdtemp()) / "package"
        files = files or {"main.qml": "Item {}\n", "metadata.json": STOCK_METADATA, "main.xml": STOCK_CONFIG}
        plasmoids.lay_out_fork(name, fake_tarball(files, plasmoids.FORKS[name].directory), destination)
        return destination

    def test_fork_metadata_is_rewritten(self):
        package = self.lay_out(name="power")
        metadata = json.loads((package / "metadata.json").read_text())
        self.assertEqual(metadata["KPlugin"]["Id"], "org.ichor.power")
        self.assertEqual(metadata["KPackageStructure"], "Plasma/Applet")
        self.assertEqual(metadata["X-Plasma-API-Minimum-Version"], "6.0")
        self.assertEqual(metadata["KPlugin"]["Name[de]"], "Netzwerke")
        for key in plasmoids.DROPPED_METADATA:
            self.assertNotIn(key, metadata)

    def test_wrapper_metadata_has_no_notification_area_category(self):
        package = self.lay_out()
        self.assertNotIn("NotificationAreaCategory", (package / "metadata.json").read_text())

    def test_the_fork_config_keeps_its_entries_and_gains_the_leading_gap(self):
        package = self.lay_out()
        schema = ElementTree.parse(package / "contents/config/main.xml").getroot()
        namespace = {"k": "http://www.kde.org/standards/kcfg/1.0"}
        names = [entry.get("name") for entry in schema.findall("k:group[@name='General']/k:entry", namespace)]
        self.assertEqual(sorted(names), ["currentTab", "leadingGap"])

    def test_only_top_level_qml_config_and_metadata_are_taken(self):
        package = self.lay_out({"main.qml": "", "metadata.json": STOCK_METADATA, "main.xml": STOCK_CONFIG, "CMakeLists.txt": "", "README.txt": "", "plugin/x.qml": ""})
        taken = sorted(str(path.relative_to(package)) for path in package.rglob("*") if path.is_file())
        self.assertEqual(taken, ["contents/code/ichor.js", "contents/config/main.xml", "contents/ui/IchorGlyph.qml", "contents/ui/main.qml", "metadata.json"])

    def test_fork_sources_match_the_tested_plasma(self):
        version = tested_kwin().split("-")[0]
        rows = [line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines()]
        for fork in plasmoids.FORKS.values():
            self.assertEqual([row[1] for row in rows if row[0] == fork.source], [version])
        self.assertEqual([row[1] for row in rows if row[0] == "ichor-notifications-source"], [version])

    def test_a_build_without_tarballs_makes_only_the_own_plasmoids(self):
        built = plasmoids.build_all(Path(tempfile.mkdtemp()))
        self.assertEqual(built, [plasmoids.plugin_id(name) for name in plasmoids.OWN])


def unit_file(name):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    parser.read(REPO / "systemd" / name)
    return parser


class ScreensScript(unittest.TestCase):
    def test_kwin_script_metadata_and_enable_key_agree(self):
        script = REPO / "kwin/ichor-screens"
        metadata = json.loads((script / "metadata.json").read_text())
        self.assertEqual(metadata["KPackageStructure"], "KWin/Script")
        self.assertEqual(metadata["X-Plasma-API"], "javascript")
        self.assertEqual(metadata["KPlugin"]["Id"], script.name)
        self.assertIn(Setting("kwinrc", "Plugins", f"{script.name}Enabled", "true"), bar.settings())
        unit = f"{script.name}.service"
        self.assertIn(f'"{unit}"', (script / "contents/code/main.js").read_text())
        self.assertTrue((REPO / "systemd" / unit).is_file())

    def test_screens_unit_waits_for_the_lock(self):
        screens, session = unit_file("ichor-screens.service"), unit_file("ichor-session.service")
        for unit in (screens, session):
            self.assertEqual(unit["Service"]["Environment"], "ICHOR_LOCK_WAIT=600")
            self.assertEqual(unit["Service"]["ExecStart"], "@ICHOR_REPO@/install --session")
        self.assertEqual(screens["Service"]["Type"], "oneshot")
        self.assertFalse(screens.has_section("Install"))

    def test_a_burst_of_screen_signals_is_never_rate_limited(self):
        self.assertEqual(unit_file("ichor-screens.service")["Unit"]["StartLimitIntervalSec"], "0")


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
        tarballs = pinned_tarballs()
        if not tarballs:
            self.skipTest("the pinned plasma sources are not in ichor_cache")
        self.lock = Path(tempfile.mkdtemp()) / "downloads.tsv"
        self.lock.write_text("".join(
            f"{fork.source}\t6.8.4\t{tarballs[name].as_uri()}\t{hashlib.sha256(tarballs[name].read_bytes()).hexdigest()}\n"
            for name, fork in plasmoids.FORKS.items()))
        self.fakes = Path(tempfile.mkdtemp())
        for tool in ("kreadconfig6", "kwriteconfig6"):
            (self.fakes / tool).write_text(FAKE.format(python=sys.executable))
        (self.fakes / "systemctl").write_text('#!/bin/sh\necho "systemctl $*" >> "$FAKES/calls"\n')
        (self.fakes / "rpm").write_text('#!/bin/sh\n[ -f "$FAKES/bell" ] && cat "$FAKES/bell"\nexit 0\n')
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.home = Path(tempfile.mkdtemp())

    def run_step(self):
        step = (REPO / "steps/system/40-bar.sh").read_text()
        return run_install("--system", steps={"system/40-bar.sh": step}, env={
            "HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_DATA_HOME": str(self.home / ".local/share"),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes),
            "ICHOR_DOWNLOADS_LOCK": str(self.lock), "ICHOR_CACHE": str(self.home / "cache")})

    def test_places_the_plasmoids_stamps_them_and_leaves_the_launcher_alone(self):
        launcher = self.home / ".local/share/plasma/plasmoids/org.ichor.launcher/metadata.json"
        launcher.parent.mkdir(parents=True)
        launcher.write_text("{}")
        first = self.run_step()
        stamp = self.home / ".local/state/ichor/bar.wanted"
        before = stamp.read_text()
        staged = self.home / ".local/state/ichor/build/org.ichor.launcher/contents/ui/main.qml"
        staged.parent.mkdir(parents=True)
        staged.write_text("Item {}\n")
        second = self.run_step()
        self.assertEqual(stamp.read_text(), before)
        self.assertEqual((first.returncode, second.returncode), (0, 0), first.stderr + second.stderr)
        for name in (bar.PAGER, bar.CLOCK, bar.VITALS, *(fork.plugin for fork in plasmoids.FORKS.values())):
            self.assertTrue((self.home / ".local/share/plasma/plasmoids" / name / "metadata.json").is_file())
        self.assertEqual(launcher.read_text(), "{}")
        self.assertRegex((self.home / ".local/state/ichor/bar.wanted").read_text(), r"^[0-9a-f]{64}\n$")
        self.assertIn("ichor: system changed=0", second.stdout)
        self.assertNotIn("ichor: system changed=0", first.stdout)

    def test_places_the_screens_script_and_unit_and_stamps_the_script(self):
        first, second = self.run_step(), self.run_step()
        self.assertEqual((first.returncode, second.returncode), (0, 0), first.stderr + second.stderr)
        script = self.home / ".local/share/kwin/scripts/ichor-screens"
        for relative in ("metadata.json", "contents/code/main.js"):
            self.assertEqual((script / relative).read_bytes(), (REPO / "kwin/ichor-screens" / relative).read_bytes())
        unit = (self.home / ".config/systemd/user/ichor-screens.service").read_text()
        self.assertIn(f"ExecStart={REPO}/install --session", unit)
        self.assertNotIn("@ICHOR_REPO@", unit)
        self.assertRegex((self.home / ".local/state/ichor/screens.wanted").read_text(), r"^[0-9a-f]{64}\n$")
        calls = (self.fakes / "calls").read_text().splitlines()
        self.assertEqual(calls, ["systemctl --user daemon-reload"])
        self.assertIn("ichor: system changed=0", second.stdout)

    def test_an_edited_screens_script_is_restored_with_its_stamp(self):
        self.run_step()
        placed = self.home / ".local/share/kwin/scripts/ichor-screens/contents/code/main.js"
        stamp = self.home / ".local/state/ichor/screens.wanted"
        before = stamp.read_text()
        placed.write_text("edited\n")
        self.run_step()
        self.assertEqual(placed.read_bytes(), (REPO / "kwin/ichor-screens/contents/code/main.js").read_bytes())
        self.assertEqual(stamp.read_text(), before)

    def test_a_new_bell_package_asks_for_a_shell_restart(self):
        self.run_step()
        stamp = self.home / ".local/state/ichor/bar.wanted"
        before = stamp.read_text()
        (self.fakes / "bell").write_text("ichor-notifications-6.8.4-1.ichor1.aaaa.fc45\n")
        self.run_step()
        installed = stamp.read_text()
        self.assertNotEqual(installed, before)
        (self.fakes / "bell").write_text("ichor-notifications-6.8.4-1.ichor1.bbbb.fc45\n")
        self.run_step()
        self.assertNotEqual(stamp.read_text(), installed)


if __name__ == "__main__":
    unittest.main()
