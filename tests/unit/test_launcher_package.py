import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import launcher
from tests.unit.helpers import REPO

PACKAGE = REPO / "plasmoids" / "org.ichor.launcher"
SOURCES = [*PACKAGE.rglob("*.qml"), *PACKAGE.rglob("*.js")]
CHART_ITEM = re.compile(r"\b[Cc]hart\.(\w+)")
IMAGE = re.compile(r'"\.\./images/([^"]+)"')
GLYPH = re.compile(r"\bGlyph \{([^{}]*)\}")
ALLOWED_NUMBERS = {"0", "1", "2"}
ALLOWED_NUMBER_FILES = {"age.js"}


def code(path):
    return source_code(path.read_text())


def source_code(text):
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    return "\n".join(line for line in text.splitlines() if not re.match(r"\s*(import|pragma)\b", line))


def hand_typed_values(text):
    raw = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    colours = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", raw)
    numbers = set(re.findall(r"(?<![\w])\d*\.?\d+", source_code(text))) - ALLOWED_NUMBERS
    return colours, numbers


def evaluate(script_path, expression):
    source = script_path.read_text()
    result = subprocess.run(["node", "-e", f"{source}\nprocess.stdout.write(JSON.stringify({expression}))"],
                            capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class Package(unittest.TestCase):
    def test_metadata_provides_the_launcher_menu(self):
        metadata = json.loads((PACKAGE / "metadata.json").read_text())
        self.assertEqual(metadata["KPlugin"]["Id"], "org.ichor.launcher")
        self.assertEqual(metadata["KPackageStructure"], "Plasma/Applet")
        self.assertEqual(metadata["X-Plasma-API-Minimum-Version"], "6.0")
        self.assertEqual(metadata["X-Plasma-Provides"], ["org.kde.plasma.launchermenu"])

    def test_qml_has_no_hand_typed_values(self):
        self.assertTrue(SOURCES)
        for path in SOURCES:
            colours, numbers = hand_typed_values(path.read_text())
            self.assertEqual(colours, [], path.name)
            if path.name not in ALLOWED_NUMBER_FILES:
                self.assertEqual(numbers, set(), path.name)

    def test_every_chart_property_used_exists(self):
        used = {name for path in SOURCES for name in CHART_ITEM.findall(path.read_text())}
        self.assertEqual(used - set(launcher.kickoff_values()), set())

    def test_every_image_used_is_generated(self):
        images = launcher.images("kickoff")
        for path in SOURCES:
            text = path.read_text()
            for name in IMAGE.findall(text):
                self.assertTrue(any(image.startswith(name) for image in images), f"{path.name}: {name}")
            for block in GLYPH.findall(text):
                name, token = (re.search(rf'{key}: "([^"]+)"', block) for key in ("name", "token"))
                if name and token:
                    self.assertIn(f"glyph-{name.group(1)}-{token.group(1)}.svg", images, path.name)

    def test_staging_starts_from_nothing_and_adds_the_generated_files(self):
        target = Path(tempfile.mkdtemp()) / "build" / "org.ichor.launcher"
        launcher.stage_kickoff(target)
        (target / "stale.qml").write_text("x")
        launcher.stage_kickoff(target)
        self.assertFalse((target / "stale.qml").exists())
        self.assertTrue((target / "metadata.json").is_file())
        self.assertTrue((target / "contents/ui/main.qml").is_file())
        self.assertEqual((target / "contents/ui/Chart.qml").read_text(), launcher.chart_qml(launcher.kickoff_values()))
        self.assertEqual({path.name for path in (target / "contents/images").iterdir()}, set(launcher.images("kickoff")))

    def test_every_component_is_registered(self):
        registered = {line.split()[-1] for line in (PACKAGE / "contents/ui/qmldir").read_text().splitlines()}
        components = {path.name for path in (PACKAGE / "contents/ui").glob("*.qml") if path.name != "main.qml"}
        self.assertEqual(components - {"Chart.qml"}, registered - {"Chart.qml"})


def added_lines(patch):
    return "\n".join(line[1:] for line in patch.read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


class KRunnerPackage(unittest.TestCase):
    package = REPO / "packages" / "ichor-krunner"
    overlay = package / "overlay" / "qml"
    patch = package / "ichor-runcommand.patch"

    def hand_written(self):
        return {path.name: path.read_text() for path in sorted(self.overlay.iterdir())
                if path.suffix in (".qml", ".js") and path.name != "Chart.qml"} | {"patch": added_lines(self.patch)}
    source_row = ("ichor-krunner-source", "6.8.4", "https://download.kde.org/stable/plasma/6.8.4/plasma-workspace-6.8.4.tar.xz",
                  "3e2038802b7317ffdd11d43282e92447dd8586bb564561b95e3273879d27f918")

    def test_krunner_overlay_installs_only_the_binary(self):
        cmake = (self.package / "overlay/CMakeLists.txt").read_text()
        installs = re.findall(r"\binstall\(([^)]*)\)", cmake)
        self.assertEqual(len(installs), 1, installs)
        self.assertIn("ichor-krunner", installs[0])
        spec = (self.package / "ichor-krunner.spec").read_text()
        listed = spec.split("%files", 1)[1].split("\n\n")[0].splitlines()[1:]
        self.assertEqual([line.split()[0] for line in listed if line.strip()], ["%license", "%{_kf6_bindir}/ichor-krunner"])

    def test_krunner_overlay_is_the_generator_output(self):
        generated = launcher.krunner_files()
        for relative, text in generated.items():
            self.assertEqual((self.package / "overlay" / relative).read_text(), text, relative)
        committed = {f"qml/images/{path.name}" for path in (self.overlay / "images").iterdir()}
        self.assertEqual(committed, {name for name in generated if name.startswith("qml/images/")})

    def test_krunner_qml_has_no_hand_typed_values(self):
        written = self.hand_written()
        self.assertGreater(len(written), 2)
        for name, text in written.items():
            colours, numbers = hand_typed_values(text)
            self.assertEqual((colours, numbers), ([], set()), name)

    def test_krunner_chart_properties_exist(self):
        used = {name for text in self.hand_written().values() for name in CHART_ITEM.findall(text)}
        self.assertGreater(len(used), 20)
        self.assertEqual(used - set(launcher.krunner_values()), set())

    def test_krunner_images_named_in_qml_are_generated(self):
        images = launcher.images("krunner")
        named = {name for text in self.hand_written().values() for name in re.findall(r'"images/([^"+]+[.]svg)"', text)}
        self.assertTrue(named)
        self.assertEqual(named - set(images), set())

    def test_krunner_module_lists_every_overlay_file(self):
        cmake = (self.package / "overlay/CMakeLists.txt").read_text()
        listed = set(re.search(r"QML_FILES\n(.*?)\n\s*RESOURCES", cmake, re.S).group(1).split())
        files = {f"qml/{path.name}" for path in self.overlay.iterdir() if path.suffix in (".qml", ".js")}
        self.assertEqual(listed, files | {"qml/RunCommand.qml"})
        self.assertIn("qml/images/*.svg", cmake)
        self.assertIn("qml/Chart.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE", cmake)

    def test_the_patch_changes_run_command_only_and_the_spec_applies_it(self):
        touched = re.findall(r"^\+\+\+ b/(\S+)", self.patch.read_text(), re.M)
        self.assertEqual(touched, ["krunner/qml/RunCommand.qml"])
        self.assertRegex((self.package / "ichor-krunner.spec").read_text(), r"(?m)^Patch0:\s+ichor-runcommand[.]patch$")

    def test_krunner_source_is_pinned(self):
        rows = [line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines()]
        self.assertIn(list(self.source_row), rows)
        version = re.search(r"^Version:\s*(\S+)", (self.package / "ichor-krunner.spec").read_text(), re.M).group(1)
        self.assertEqual(version, self.source_row[1])

    def test_abi_tested_holds_the_krunner_devel_set(self):
        tested = (REPO / "lock/abi.tested").read_text().split()
        for name in ("plasma-workspace-devel", "libplasma-devel", "layer-shell-qt-devel", "kf6-krunner-devel"):
            self.assertEqual(len([row for row in tested if row.startswith(name + "-")]), 1, name)
        self.assertEqual((self.package / "abi.rpms").read_text().split(),
                         ["libkworkspace6", "libplasma", "layer-shell-qt", "kf6-krunner"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Scripts(unittest.TestCase):
    def test_age_formats_like_the_chart(self):
        script = PACKAGE / "contents/ui/age.js"
        for minutes, text in ((0, "just now"), (2, "2 min ago"), (30, "30 min ago"), (61, "1 h ago"), (49 * 60, "2 d ago")):
            self.assertEqual(evaluate(script, f"relativeAge(0, {minutes * 60000})"), text)

    def test_runner_rows_are_classified_by_what_the_model_carries(self):
        script = PACKAGE / "contents/ui/rows.js"
        for favorite, url, kind in (("applications:org.kde.dolphin.desktop", "", "app"), ("", "file:///home/a/b.md", "file"),
                                    ("", "applications:kcm_firewall.desktop", "setting"), ("", "", "other")):
            self.assertEqual(evaluate(script, f"kind({json.dumps(favorite)}, {json.dumps(url)})"), kind)

    def test_app_glyphs_follow_the_icon_then_the_desktop_id(self):
        script = PACKAGE / "contents/ui/rows.js"
        chart = {"glyphByIcon": launcher.app_glyphs(), "glyphByDesktopId": {"org.mozilla.firefox.desktop": "globe"}}
        found = evaluate(script, f"[appGlyph({json.dumps(chart)}, 'applications:org.mozilla.firefox.desktop', {{}}),"
                                 f" appGlyph({json.dumps(chart)}, 'x.desktop', 'org.kde.dolphin'),"
                                 f" appGlyph({json.dumps(chart)}, 'x.desktop', 'unknown')]")
        self.assertEqual(found, ["globe", "folder", ""])

    def test_home_is_collapsed_only_on_a_path_boundary(self):
        script = PACKAGE / "contents/ui/rows.js"
        found = evaluate(script, "[tilde('/home/a/notes', '/home/a'), tilde('/home/a', '/home/a'), tilde('/home/ab/notes', '/home/a')]")
        self.assertEqual(found, ["~/notes", "~", "/home/ab/notes"])

    def test_krunner_rows_follow_the_match_id_not_the_category(self):
        script = REPO / "packages/ichor-krunner/overlay/qml/rows.js"
        groups = json.dumps(launcher.groups())
        ids = ["exec://firefox", "file:///home/fedora/notes/firewall-rules.md", "krunner_systemsettings_kcm_firewall",
               "calculator_1+1", "exec://file://"]
        found = evaluate(script, f"{json.dumps(ids)}.map(id => groupOf({groups}, id))")
        self.assertEqual(found, [0, 1, 2, 3, 0])
        self.assertEqual(evaluate(script, "[0, 1, 2, 3].map(kindOf)"), ["app", "file", "setting", "other"])

    def test_krunner_icons_pick_a_tile_or_a_file_glyph(self):
        script = REPO / "packages/ichor-krunner/overlay/qml/rows.js"
        chart = json.dumps({"glyphByIcon": launcher.app_glyphs()})
        found = evaluate(script, f"[iconGlyph({chart}, 'org.mozilla.firefox'), iconGlyph({chart}, 'unknown'), iconGlyph({chart}, {{}})]")
        self.assertEqual(found, ["globe", "", ""])
        names = ["inode-directory", "image-png", "text-markdown", "folder-documents"]
        self.assertEqual(evaluate(script, f"{json.dumps(names)}.map(fileGlyph)"), ["folder", "image", "doc", "folder"])

    def test_krunner_position_is_one_flat_index_across_groups(self):
        script = REPO / "packages/ichor-krunner/overlay/qml/rows.js"
        counts = "[2, 0, 3, 1]"
        self.assertEqual(evaluate(script, f"[total({counts}), offsets({counts}), empty([[], [], []])]"),
                         [6, [0, 2, 2, 5], [0, 0, 0, 0]])
        found = evaluate(script, f"[0, 1, 2, 4, 5, 6, -1].map(flat => locate({counts}, flat))")
        self.assertEqual(found, [{"group": 0, "row": 0}, {"group": 0, "row": 1}, {"group": 2, "row": 0},
                                 {"group": 2, "row": 2}, {"group": 3, "row": 0}, None, None])

    def test_tab_jumps_to_the_start_of_the_next_non_empty_group_and_back(self):
        script = REPO / "packages/ichor-krunner/overlay/qml/rows.js"
        counts = "[2, 0, 3, 1]"
        found = evaluate(script, f"[[0, 1], [1, 1], [2, 1], [5, 1], [1, -1], [3, -1], [2, -1], [0, -1]].map(a => groupStart({counts}, a[0], a[1]))")
        self.assertEqual(found, [2, 2, 5, -1, 0, 2, 0, -1])

    def test_file_urls_split_into_folder_and_exact_name(self):
        script = PACKAGE / "contents/ui/rows.js"
        found = evaluate(script, "[split('file:///home/a/my%20notes/x[1].md'), exactFilter('x[1]*.md')]")
        self.assertEqual(found[0], {"directoryUrl": "file:///home/a/my%20notes", "directory": "/home/a/my notes", "name": "x[1].md"})
        self.assertEqual(found[1], "x[[]1][*].md")


if __name__ == "__main__":
    unittest.main()
