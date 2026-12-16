import json
import re
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from generate import overview
from tests.unit.helpers import REPO
from tests.unit.test_plasmoids import pinned

PACKAGE = REPO / "packages/ichor-overview"
SPEC = (PACKAGE / "ichor-overview.spec").read_text()
KWIN_SHA256 = "f5aab060c861f0961b747585da631d7bd781052d5096335af2afbec535daad2b"
KWIN_PARTS = ("src/plugins/overview/", "src/plugins/private/")


def lock_row(name):
    return next(line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines() if line.startswith(name + "\t"))


def prep_script():
    body = SPEC.split("%prep\n", 1)[1].split("\n%build", 1)[0]
    lines = [line for line in body.splitlines() if not line.startswith("%autosetup")]
    return "set -e\n" + "\n".join(lines).replace("%{_sourcedir}", str(PACKAGE))


def prepared_tree(tarball):
    root = Path(tempfile.mkdtemp(prefix="ichor-overview-"))
    with tarfile.open(tarball) as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name.removeprefix("kwin-6.8.4/").startswith(KWIN_PARTS):
                target = root / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
    tree = root / "kwin-6.8.4"
    for patch in sorted(PACKAGE.glob("*.patch")):
        subprocess.run(["patch", "-p1", "--batch", "-s", "-i", str(patch)], cwd=tree, check=True)
    subprocess.run(["bash", "-c", prep_script()], cwd=tree, check=True)
    return tree / "ichor-overview"


class Package(unittest.TestCase):
    def test_source_pin_is_the_checked_kwin_tarball(self):
        row = lock_row("ichor-overview-source")
        self.assertEqual(row[1], "6.8.4")
        self.assertEqual(row[2], "https://download.kde.org/stable/plasma/6.8.4/kwin-6.8.4.tar.xz")
        self.assertEqual(row[3], KWIN_SHA256)

    def test_spec_ties_the_plugin_to_the_kwin_it_was_built_against(self):
        self.assertIn("Requires:       kwin = %{kwin_evr}", SPEC)
        self.assertIn("BuildRequires:  cmake(KWin)", SPEC)
        self.assertIn("BuildRequires:  kwin-devel", SPEC)
        self.assertIn("%{?ichor_key:.%{ichor_key}}", next(line for line in SPEC.splitlines() if line.startswith("Release:")))

    def test_every_patch_in_the_package_is_applied(self):
        declared = re.findall(r"^Patch\d+:\s+(\S+)", SPEC, re.M)
        self.assertEqual(sorted(declared), sorted(path.name for path in PACKAGE.glob("*.patch")))

    def test_system_step_builds_ichor_overview_with_the_other_packages(self):
        loop = re.search(r"for name in ([\w -]+); do\n\s+build_package", (REPO / "steps/system/20-packages.sh").read_text())
        self.assertIn("ichor-overview", loop.group(1).split())

    def test_plugin_metadata_is_the_fork_not_the_stock_effect(self):
        metadata = json.loads((PACKAGE / "files/metadata.json").read_text())
        self.assertEqual(metadata["KPlugin"]["Id"], "ichor_overview")
        self.assertEqual(metadata["KPlugin"]["Name"], "Ichor Overview")
        self.assertIs(metadata["KPlugin"]["EnabledByDefault"], False)
        self.assertNotIn("X-KDE-ConfigModule", metadata)
        self.assertIn("%{_kf6_qtplugindir}/kwin/effects/plugins/ichor_overview.so", SPEC)


@unittest.skipUnless(pinned("ichor-overview-source"), "the pinned kwin source is not in ichor_cache")
class PreparedSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = prepared_tree(pinned("ichor-overview-source"))
        cls.cmake = (cls.tree / "CMakeLists.txt").read_text()

    def read(self, name):
        return (self.tree / name).read_text()

    def test_cmake_builds_every_file_the_prep_leaves(self):
        listed = re.search(r"QML_FILES\s+(.*?)\)", self.cmake, re.S).group(1).split()
        self.assertEqual(sorted(listed), sorted(str(path.relative_to(self.tree)) for path in self.tree.rglob("*.qml")))
        for source in ("main.cpp", "overvieweffect.cpp", "ichor_overviewconfig.kcfgc", "metadata.json"):
            self.assertIn(source, self.cmake + self.read("main.cpp"))
            self.assertTrue((self.tree / source).is_file(), source)

    def test_nothing_still_carries_the_stock_names(self):
        for name in ("main.cpp", "overvieweffect.cpp", "overvieweffect.h", "ichor_overviewconfig.kcfgc"):
            self.assertIsNone(re.search(r"(?<!Ichor)Overview(Effect|Config)", self.read(name)), name)
        self.assertIn("File=ichor_overviewconfig.kcfg", self.read("ichor_overviewconfig.kcfgc"))
        self.assertIn('<group name="Effect-ichor_overview">', self.read("ichor_overviewconfig.kcfg"))
        self.assertIn('#include "ichor_overviewconfig.h"', self.read("overvieweffect.cpp"))
        self.assertIn('"org.kde.ichor.overview"', self.read("overvieweffect.cpp"))
        self.assertIn('"metadata.json"', self.read("main.cpp"))
        self.assertIn("URI org.kde.ichor.overview", self.cmake)

    def test_the_fork_drops_krunner_and_milou(self):
        for name in ("overvieweffect.cpp", "overvieweffect.h", "Main.qml"):
            self.assertIsNone(re.search(r"RunnerManager|milou|Milou|m_manager", self.read(name)), name)

    def test_private_types_are_reached_through_the_qualifier(self):
        for name in ("WindowHeap.qml", "WindowHeapDelegate.qml"):
            text = self.read(name)
            self.assertIn("import org.kde.kwin.private.effects as Expo", text, name)
            self.assertIsNone(re.search(r"(?<![.\w])Expo(Cell|Layout|Area)\b", text), name)
        for name in ("Main.qml", "DesktopBar.qml", "DesktopView.qml"):
            self.assertNotRegex(self.read(name), r"import org\.kde\.kwin\.private\.effects\s*$")

    def test_every_metric_the_qml_reads_is_generated(self):
        used = {name for path in self.tree.glob("*.qml") for name in re.findall(r"\bIchorMetrics\.(\w+)", path.read_text())}
        self.assertEqual(sorted(used - overview.metrics().keys()), [])

    def test_the_wallpaper_is_full_bleed_and_dimmed_not_blurred(self):
        main = self.read("Main.qml")
        self.assertIn("import org.kde.ichor.overview\n", main)
        self.assertNotRegex(main, r"FastBlur|id: underlay")
        for name in ("floor", "wallpaperOpacity", "shade"):
            self.assertIn(f"IchorMetrics.{name}", main)
        self.assertRegex(main, r"Kirigami\.ShadowedTexture \{\s+anchors\.fill: parent\s+visible: gridVal > 0")

    def test_the_hover_ring_is_the_charts(self):
        ring = re.search(r"Rectangle \{\s+border\.width: (.*)\s+border\.color: (.*)\s+anchors\.fill: parent\s+anchors\.margins: -border\.width\s+radius: (.*)", self.read("WindowHeapDelegate.qml"))
        self.assertEqual(ring.groups(), ("IchorMetrics.ringWidth", "IchorMetrics.ringColor", "IchorMetrics.ringRadius"))

    def test_the_label_row_is_the_charts_and_the_close_button_is_gone(self):
        text = self.read("WindowHeapDelegate.qml")
        row = re.search(r"Row \{\s+id: label\b.*?\n        \}\n", text, re.S).group()
        for name in ("labelGap", "labelMarginTop", "labelIconSize", "labelFontSize", "labelColorHover", "labelColorRest"):
            self.assertIn(f"IchorMetrics.{name}", row)
        self.assertNotIn("background", row)
        self.assertRegex(text, r"bottomMargin: IchorMetrics\.labelMarginTop \+ label\.height")
        self.assertNotRegex(text, r"closeButton|window-close|icon\.height / 4")

    def test_the_card_shadow_sits_behind_the_thumbnail_from_the_metrics(self):
        text = self.read("WindowHeapDelegate.qml")
        shadow = text[:text.index("id: thumbSource")]
        for name in ("shadowOffsetY", "shadowRadius", "shadowSamples", "shadowColor", "shadowSpread", "shadowOutline", "shadowOutlineColor", "cardRadius"):
            self.assertIn(f"IchorMetrics.{name}", shadow)
        self.assertNotIn("Qt.rgba", shadow)
        self.assertIn("DropShadow {", shadow)

    def test_the_strip_is_the_charts_on_every_monitor(self):
        bar = self.read("DesktopBar.qml")
        for name in ("stripThumbWidth", "stripThumbHeight", "stripThumbRadius", "stripGap", "stripAddSize", "stripAddIconSize",
                     "stripActiveRingWidth", "stripActiveRingColor", "stripInactiveRingWidth", "stripInactiveRingColor", "portraitStripScale"):
            self.assertIn(f"IchorMetrics.{name}", bar)
        self.assertIn("ShapePath.DashLine", bar)
        self.assertIn('"list-add-symbolic"', bar)
        self.assertNotRegex(bar, r"Highlight|startEditing|gridUnit|PC3\.Button \{\s+width")
        self.assertRegex(self.read("Main.qml"), r"anchors\.topMargin: IchorMetrics\.stripTop\s+anchors\.horizontalCenter: parent\.horizontalCenter")

    def test_the_search_field_is_the_charts_and_only_on_the_main_monitor(self):
        main = self.read("Main.qml")
        self.assertIn("hasSearch: targetScreen === KWinComponents.Workspace.screenOrder[0]", main)
        self.assertIn('"edit-find-symbolic"', main)
        self.assertIn('i18nd("kwin", "Type to filter windows")', main)
        for name in ("searchWidth", "searchHeight", "searchRadius", "searchBackground", "searchBorder", "searchBorderWidth", "searchPadding", "searchGap",
                     "searchPlaceholderColor", "searchGapBelowStrip", "heapGapBelowSearch", "heapGapBelowStrip"):
            self.assertIn(f"IchorMetrics.{name}", main)
        self.assertNotIn("PlasmaExtras.SearchField", main)
        self.assertRegex(main, r"Rectangle \{\s+visible: container\.hasSearch")

    def test_typing_on_a_monitor_without_the_search_field_filters_every_screen(self):
        main = self.read("Main.qml")
        handler = main[main.index("Keys.onPressed:"):main.index("Keys.priority")]
        self.assertLess(handler.index("container.isTyped(event)"), handler.index("Qt.Key_Plus"))
        self.assertIn("!container.hasSearch && gridVal !== 1 && container.isTyped(event)", handler)
        self.assertIn("!container.hasSearch && gridVal !== 1 && event.key === Qt.Key_Backspace", handler)
        self.assertIn("container.editSearch(effect.searchText + event.text)", handler)
        self.assertIn("container.editSearch(effect.searchText.slice(0, -1))", handler)
        self.assertIn("Keys.forwardTo: [allDesktopHeaps.currentHeap, searchField, searchResults]", main)

    def test_the_heap_starts_below_the_strip_and_the_search(self):
        main = self.read("Main.qml")
        inset = re.search(r"property int minY: (.*?)\n    property int maxWidth", main, re.S).group(1)
        for name in ("stripTop", "searchGapBelowStrip", "searchHeight", "heapGapBelowSearch", "heapGapBelowStrip"):
            self.assertIn(f"IchorMetrics.{name}", inset)
        self.assertIn("bar.implicitHeight", inset)

    def test_the_metrics_singleton_is_in_the_module(self):
        self.assertIn("QT_QML_SINGLETON_TYPE TRUE", self.cmake)
        self.assertEqual(self.read("qml/IchorMetrics.qml"), (PACKAGE / "files/qml/IchorMetrics.qml").read_text())


if __name__ == "__main__":
    unittest.main()
