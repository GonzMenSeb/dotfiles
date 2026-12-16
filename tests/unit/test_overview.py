import inspect
import json
import re
import unittest

from generate import overview
from generate.chart import load_surface
from generate.look import Setting
from generate.qmlmetrics import singleton
from tests.unit.helpers import REPO

SURFACES = {"overview": load_surface("overview"), "windows": load_surface("windows"), "geometry": load_surface("geometry")}
ALL = {key: value for surface in SURFACES.values() for key, value in surface.items()}


class Metrics(unittest.TestCase):
    def test_metrics_come_from_the_overview_spec(self):
        m = overview.metrics()
        for key, expected in {
            "ringWidth": 3, "ringColor": "#a3121f", "ringRadius": 13, "wallpaperOpacity": 0.8, "floor": "#060506",
            "stripThumbWidth": 64, "stripThumbHeight": 38, "stripGap": 8, "stripActiveRingColor": "#d42a35",
            "searchWidth": 260, "searchHeight": 30, "searchGapBelowStrip": 14, "heapGapBelowSearch": 26,
            "heapGapBelowStrip": 40, "labelIconSize": 18, "labelFontSize": 12, "labelMarginTop": 10, "labelGap": 6,
            "shadowOutline": 1, "shadowOffsetY": 16, "shadowBlur": 40, "shadowSpread": -10, "shadowAlpha": 0.8,
            "stripAddSize": 38, "searchPadding": 10, "portraitStripScale": 0.8,
        }.items():
            self.assertEqual(m[key], expected, key)

    def test_generator_reads_only_entries(self):
        self.assertEqual([key for key in overview.SPEC_KEYS if key not in ALL], [])
        source = inspect.getsource(overview)
        used = set(re.findall(r'"((?:overview|windows|geometry)\.[\w.-]+)"', source))
        self.assertEqual(sorted(used - set(overview.SPEC_KEYS)), [])
        for page in ("overview", "windows"):
            derived = json.loads((REPO / "spec" / "surfaces" / f"{page}.json").read_text())["derived"]
            self.assertEqual([item["key"] for item in derived if f'"{item["key"]}"' in source], [])

    def test_disagreeing_monitors_are_refused(self):
        spec = {**overview.spec(), "overview.wallpaper.opacity.right": 0.5}
        with self.assertRaises(ValueError):
            overview.only(spec, *(f"overview.wallpaper.opacity.{screen}" for screen in ("left", "main", "right")))

    def test_committed_metrics_file_matches_the_generator(self):
        committed = (REPO / "packages/ichor-overview/files/qml/IchorMetrics.qml").read_text()
        self.assertEqual(committed, overview.metrics_qml())

    def test_the_fork_replaces_the_stock_overview_in_kwinrc(self):
        rows = {(s.group, s.key): s.value for s in overview.settings() if s.file == "kwinrc"}
        self.assertEqual(rows, {
            ("Plugins", "overviewEnabled"): "false", ("Plugins", "ichor_overviewEnabled"): "true",
            ("Effect-ichor_overview", "BorderActivate"): "7", ("Effect-ichor_overview", "FilterWindows"): "true",
            ("Effect-ichor_overview", "IgnoreMinimized"): "false", ("Effect-ichor_overview", "OrganizedGrid"): "true",
        })
        self.assertTrue(all(isinstance(s, Setting) for s in overview.settings()))

    def test_singleton_text_is_typed(self):
        text = singleton("M", {"a": 3, "b": 0.8, "c": "#a3121f", "d": "rgba(6,5,6,.55)"})
        self.assertIn("pragma Singleton", text)
        self.assertIn("readonly property int a: 3", text)
        self.assertIn("readonly property real b: 0.8", text)
        self.assertIn('readonly property color c: "#a3121f"', text)
        self.assertIn("readonly property color d: Qt.rgba(6/255, 5/255, 6/255, 0.55)", text)


if __name__ == "__main__":
    unittest.main()
