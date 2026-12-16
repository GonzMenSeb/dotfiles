import inspect
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from generate import switcher
from generate.chart import load_surface
from tests.unit.helpers import REPO, run_install
from tests.unit.test_launcher_steps import calls, fake_tools, kconfig_tools, logging_tools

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


STRUCTURAL_NUMBERS = {"0", "1", "0.5", "2"}
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")


class MainQml(unittest.TestCase):
    def setUp(self):
        self.text = (built() / "contents/ui/main.qml").read_text()

    def test_main_qml_uses_only_metrics_for_numbers(self):
        self.assertEqual(sorted(set(NUMBER.findall(self.text)) - STRUCTURAL_NUMBERS), [])

    def test_main_qml_reads_every_card_metric_it_draws(self):
        for name in ("cardWidth", "cardPadding", "cardRadius", "selectedBackground", "selectedRingWidth", "selectedRingColor",
                     "thumbHeight", "thumbRadius", "thumbBackground", "thumbOutline", "labelMarginTop", "labelGap",
                     "labelFontSize", "labelIconSize", "labelColorSelected", "labelColorRest", "glassPadding", "glassGap",
                     "glassBorder", "maxWidthShare"):
            self.assertIn(f"Metrics.{name}", self.text)

    def test_no_close_button_in_the_switcher(self):
        for word in ("Button", "window-close", ".close("):
            self.assertNotIn(word, self.text)

    def test_the_grid_is_declared_first_and_shown_after_the_backdrop(self):
        grid, backdrop = self.text.index("active: tabBox.visible && backdrop.count > 0"), self.text.index("id: backdrop")
        self.assertLess(grid, backdrop)
        self.assertEqual(self.text.count("Qt.ToolTip | Qt.X11BypassWindowManagerHint"), 2)

    def test_the_backdrop_is_the_screen_in_abyss_at_the_spec_alpha(self):
        tail = self.text[self.text.index("id: backdrop"):]
        self.assertIn("PlasmaCore.Dialog.NoBackground", tail)
        self.assertIn("Qt.alpha(Metrics.backdropColor, Metrics.backdropAlpha)", tail)
        for side in ("x: tabBox.screenGeometry.x", "y: tabBox.screenGeometry.y", "width: tabBox.screenGeometry.width",
                     "height: tabBox.screenGeometry.height"):
            self.assertIn(side, tail)

    def test_card_width_conflict_is_ruled(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        self.assertIn("ruling", conflicts["switcher card width"])


class SystemStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.fakes = fake_tools(kconfig_tools())
        self.root = self.home / ".local/share/kwin/tabbox"

    def install(self):
        env = {"HOME": str(self.home), "XDG_DATA_HOME": str(self.home / ".local/share"), "FAKES": str(self.fakes),
               "PATH": f"{self.fakes}:{os.environ['PATH']}"}
        steps = {"system/41-switcher.sh": 'source "$ICHOR_REPO/steps/system/41-switcher.sh"'}
        result = run_install("--system", steps=steps, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def packages(self):
        return sorted(path.name for path in self.root.iterdir())

    def test_step_syncs_one_package_and_prunes_old_ones(self):
        stale = self.root / "ichor-deadbeef"
        stale.mkdir(parents=True)
        (stale / "metadata.json").write_text("{}")
        (self.root / "thumbnail_grid").mkdir()
        self.install()
        self.assertEqual(self.packages(), sorted(["thumbnail_grid", switcher.package_id()]))
        current = self.root / switcher.package_id()
        self.assertEqual((current / "contents/ui/main.qml").read_text(), (built() / "contents/ui/main.qml").read_text())
        self.assertIn("ichor: system changed=0", self.install())
        self.assertEqual(self.packages(), sorted(["thumbnail_grid", switcher.package_id()]))

    def test_the_package_is_replaced_not_merged(self):
        current = self.root / switcher.package_id()
        current.mkdir(parents=True)
        (current / "leftover.qml").write_text("")
        self.install()
        self.assertFalse((current / "leftover.qml").exists())

    def test_settings_are_written_once(self):
        self.install()
        writes = (self.fakes / "writes").read_text().splitlines()
        self.assertEqual(sorted(writes), sorted(f"{s.file}|{s.group}|{s.key}" for s in switcher.settings()))
        self.install()
        self.assertEqual((self.fakes / "writes").read_text().splitlines(), writes)


class SessionStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.state = self.home / ".local/state/ichor"
        self.fakes = fake_tools({**kconfig_tools(), **logging_tools("busctl")})
        (self.fakes / "kconfig.json").write_text(json.dumps({"kwinrc|TabBox|LayoutName": "ichor-00000001"}))

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/41-switcher.sh"; set -eu; '
                  'ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "HOME": str(self.home),
               "XDG_STATE_HOME": str(self.home / ".local/state")}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_a_new_layout_reconfigures_kwin_once(self):
        self.assertIn("changed  switcher applied to this session", self.run_step())
        self.assertEqual(calls(self.fakes), ["busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure"])
        self.assertEqual((self.state / "switcher.applied").read_text(), "ichor-00000001\n")
        self.assertIn("ok       switcher already applied", self.run_step())
        self.assertEqual(len(calls(self.fakes)), 1)

    def test_a_changed_layout_reconfigures_again(self):
        self.run_step()
        (self.fakes / "kconfig.json").write_text(json.dumps({"kwinrc|TabBox|LayoutName": "ichor-00000002"}))
        self.assertIn("changed  switcher applied", self.run_step())
        self.assertEqual(len(calls(self.fakes)), 2)
        self.assertEqual((self.state / "switcher.applied").read_text(), "ichor-00000002\n")


if __name__ == "__main__":
    unittest.main()
