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
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(), flags=re.S)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    return "\n".join(line for line in text.splitlines() if not re.match(r"\s*(import|pragma)\b", line))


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
            raw = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(), flags=re.S)
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", raw), path.name)
            if path.name in ALLOWED_NUMBER_FILES:
                continue
            numbers = set(re.findall(r"(?<![\w])\d*\.?\d+", code(path)))
            self.assertEqual(numbers - ALLOWED_NUMBERS, set(), path.name)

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

    def test_file_urls_split_into_folder_and_exact_name(self):
        script = PACKAGE / "contents/ui/rows.js"
        found = evaluate(script, "[split('file:///home/a/my%20notes/x[1].md'), exactFilter('x[1]*.md')]")
        self.assertEqual(found[0], {"directoryUrl": "file:///home/a/my%20notes", "directory": "/home/a/my notes", "name": "x[1].md"})
        self.assertEqual(found[1], "x[[]1][*].md")


if __name__ == "__main__":
    unittest.main()
