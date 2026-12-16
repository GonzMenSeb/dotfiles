import inspect
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from generate import switcher
from generate.chart import load_surface
from tests.unit.helpers import REPO

SPEC = load_surface("switcher")


def built():
    target = Path(tempfile.mkdtemp(prefix="ichor-switcher-"))
    switcher.build(target)
    return target


class Metrics(unittest.TestCase):
    def test_metrics(self):
        m = switcher.metrics()
        self.assertEqual((m["cardWidth"], m["cardPadding"], m["cardRadius"]), (200, 8, 12))
        self.assertEqual(m["selectedBackground"], "rgba(163,18,31,.22)")
        self.assertEqual(m["selectedRingColor"], "#d42a35")
        self.assertEqual((m["thumbHeight"], m["thumbOutline"], m["thumbOutlineAlpha"]), (130, 1, 0.6))
        self.assertEqual(m["labelIconSize"], 20)
        self.assertEqual(m["backdropAlpha"], 0.3)
        self.assertEqual(m["backdropColor"], "#060506")
        self.assertEqual((m["glassPadding"], m["glassGap"], m["glassBorder"], m["glassRadius"]), (20, 16, 1, 14))

    def test_generator_reads_only_entries(self):
        self.assertEqual([key for key in switcher.SPEC_KEYS if key not in SPEC], [])
        source = inspect.getsource(switcher)
        used = set(re.findall(r'"(switcher\.[\w.-]+)"', source))
        self.assertEqual(sorted(used - set(switcher.SPEC_KEYS)), [])
        derived = json.loads((REPO / "spec" / "surfaces" / "switcher.json").read_text())["derived"]
        self.assertEqual([item["key"] for item in derived if f'"{item["key"]}"' in source], [])


class Package(unittest.TestCase):
    def test_package_tree_is_a_kwin_window_switcher(self):
        target = built()
        files = sorted(str(path.relative_to(target)) for path in target.rglob("*") if path.is_file())
        self.assertEqual(files, ["contents/ui/Metrics.qml", "contents/ui/main.qml", "contents/ui/qmldir", "metadata.json"])
        metadata = json.loads((target / "metadata.json").read_text())
        self.assertEqual(metadata["KPackageStructure"], "KWin/WindowSwitcher")
        self.assertEqual(metadata["X-Plasma-API"], "declarativeappletscript")
        self.assertEqual(metadata["KPlugin"]["Id"], switcher.package_id())
        self.assertEqual(metadata["KPlugin"]["Name"], "Ichor")
        self.assertIn("singleton Metrics", (target / "contents/ui/qmldir").read_text())
        self.assertIn("KWin.TabBoxSwitcher", (target / "contents/ui/main.qml").read_text())

    def test_id_is_deterministic_and_follows_the_spec(self):
        self.assertRegex(switcher.package_id(), r"^ichor-[0-9a-f]{8}$")
        self.assertEqual(switcher.package_id(), switcher.package_id())
        with mock.patch.object(switcher, "spec", lambda: {**SPEC, "switcher.card.width": 201}):
            changed = switcher.package_id()
        self.assertNotEqual(changed, switcher.package_id())

    def test_settings(self):
        rows = {(s.file, s.group, s.key): s.value for s in switcher.settings()}
        self.assertEqual(rows, {
            ("kwinrc", "TabBox", "LayoutName"): switcher.package_id(), ("kwinrc", "TabBox", "DesktopMode"): "1",
            ("kwinrc", "TabBox", "MultiScreenMode"): "0", ("kwinrc", "TabBox", "ShowScreenMode"): "0",
            ("kwinrc", "TabBox", "HighlightWindows"): "false",
        })


if __name__ == "__main__":
    unittest.main()
