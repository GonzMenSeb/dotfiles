import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import overview
from generate.chart import load_surface
from generate.look import Setting
from generate.qmlmetrics import singleton
from tests.unit.helpers import REPO, run_install
from tests.unit.test_kconfig import FAKE as KCONFIG_FAKE
from tests.unit.test_launcher_steps import calls, fake_tools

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
            "stripAddSize": 38, "searchPadding": 10, "portraitStripScale": 0.8, "cardRadius": 10, "cardBackground": "#0b0a0c", "shadowColor": "rgba(0,0,0,.8)", "shadowOutlineColor": "rgba(0,0,0,.6)",
        }.items():
            self.assertEqual(m[key], expected, key)

    def test_shadow_blur_matches_the_css_gaussian(self):
        m = overview.metrics()
        self.assertAlmostEqual((m["shadowRadius"] + 1) / overview.QT_DEVIATION_PER_RADIUS, m["shadowBlur"] / 2, delta=0.25)
        self.assertEqual(m["shadowSamples"], 2 * m["shadowRadius"] + 1)

    def test_the_add_tile_border_is_read_from_the_dashed_css(self):
        m = overview.metrics()
        self.assertEqual((m["stripAddBorderWidth"], m["stripAddBorderColor"]), (1, "rgba(242,235,233,.2)"))
        self.assertEqual(overview.dashed_border("2px dashed #fff"), (2, "#fff"))
        with self.assertRaises(ValueError):
            overview.dashed_border("1px solid #fff")

    def test_search_text_size_is_the_css_px_in_points(self):
        self.assertEqual(overview.metrics()["searchFontPoints"], ALL["overview.search.font_size"] * 72 / 96)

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


SYSTEM_STEP = 'source "$ICHOR_REPO/steps/system/40-overview.sh"'
NEVRA = "ichor-overview-6.8.4-1.ichor1.fc45.x86_64\n"
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects"
FAKE_RPM = '#!/bin/sh\ncat "$FAKES/nevra"\n'
FAKE_BUSCTL = '#!/bin/sh\necho "busctl $*" >>"$FAKES/calls"\ncase "$*" in *isEffectLoaded*) cat "$FAKES/loaded" ;; esac\n'


def fake_kde_tools():
    fakes = fake_tools(["rpm", "busctl"], {"rpm": FAKE_RPM, "busctl": FAKE_BUSCTL})
    for tool in ("kreadconfig6", "kwriteconfig6"):
        (fakes / tool).write_text(KCONFIG_FAKE.format(python=sys.executable))
        (fakes / tool).chmod(0o755)
    (fakes / "nevra").write_text(NEVRA)
    (fakes / "loaded").write_text("b true\n")
    return fakes


class SystemStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.fakes = fake_kde_tools()
        self.wanted = self.home / ".local/state/ichor/overview.wanted"

    def install(self):
        env = {"HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"), "FAKES": str(self.fakes),
               "PATH": f"{self.fakes}:{os.environ['PATH']}"}
        result = run_install("--system", steps={"system/40-overview.sh": SYSTEM_STEP}, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def writes(self):
        log = self.fakes / "writes"
        return log.read_text().splitlines() if log.exists() else []

    def test_first_install_writes_every_setting_and_the_stamp(self):
        self.install()
        self.assertEqual(sorted(self.writes()), sorted(f"{s.file}|{s.group}|{s.key}" for s in overview.settings()))
        self.assertRegex(self.wanted.read_text(), r"^[0-9a-f]{64}\n$")

    def test_second_install_changes_nothing(self):
        self.install()
        stamp, writes = self.wanted.read_text(), self.writes()
        self.assertIn("ichor: system changed=0", self.install())
        self.assertEqual((self.wanted.read_text(), self.writes()), (stamp, writes))

    def test_a_rebuilt_package_changes_the_stamp(self):
        self.install()
        stamp = self.wanted.read_text()
        (self.fakes / "nevra").write_text(NEVRA.replace("ichor1", "ichor2"))
        self.assertIn("changed  ~/.local/state/ichor/overview.wanted", self.install())
        self.assertNotEqual(self.wanted.read_text(), stamp)


class SessionStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.state = self.home / ".local/state/ichor"
        self.state.mkdir(parents=True)
        self.fakes = fake_kde_tools()

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/40-overview.sh"; set -eu; '
                  'ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state")}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)

    def effect_calls(self):
        return [line.removeprefix(EFFECTS + " ") for line in calls(self.fakes) if line.startswith(EFFECTS)]

    def test_the_fork_is_reloaded_after_the_stock_effect_is_unloaded(self):
        (self.state / "overview.wanted").write_text("new\n")
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.effect_calls(), ["unloadEffect s overview", "unloadEffect s ichor_overview",
                                               "loadEffect s ichor_overview", "isEffectLoaded s ichor_overview",
                                               "reconfigureEffect s ichor_overview"])
        self.assertEqual(calls(self.fakes)[-1], "busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure")
        self.assertIn("changed  overview applied to this session", result.stdout)
        self.assertEqual((self.state / "overview.applied").read_text(), "new\n")

    def test_an_applied_stamp_does_nothing(self):
        (self.state / "overview.wanted").write_text("new\n")
        self.run_step()
        before = len(calls(self.fakes))
        self.assertIn("ok       overview already applied", self.run_step().stdout)
        self.assertEqual(len(calls(self.fakes)), before)

    def test_nothing_wanted_does_nothing(self):
        self.assertIn("ok       overview already applied", self.run_step().stdout)
        self.assertEqual(calls(self.fakes), [])

    def test_a_fork_that_did_not_load_is_not_stamped(self):
        (self.state / "overview.wanted").write_text("new\n")
        (self.fakes / "loaded").write_text("b false\n")
        result = self.run_step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not load", result.stderr)
        self.assertFalse((self.state / "overview.applied").exists())


if __name__ == "__main__":
    unittest.main()
