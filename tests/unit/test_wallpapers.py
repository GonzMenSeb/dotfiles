import json
import os
import re
import subprocess
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from generate import wallpapers
from generate.chart import load_surface
from tests.unit.helpers import REPO
from tests.unit.test_spec import jpeg_size

SPEC = load_surface("wallpapers")
ORIGINALS = sorted(path.name for path in (REPO / "wallpapers").glob("ichor-*-3840x2160.jpg"))


class Originals(unittest.TestCase):
    def test_the_spec_names_every_wallpaper_the_chart_counts(self):
        self.assertEqual(len(wallpapers.names()), 19)
        self.assertEqual(len(wallpapers.names()), sum(SPEC[key] for key in wallpapers.COUNT_KEYS))

    def test_every_name_has_its_original_and_every_original_a_name(self):
        self.assertEqual(ORIGINALS, sorted(wallpapers.original(name).name for name in wallpapers.names()))

    def test_originals_are_4k_jpegs(self):
        for name in ORIGINALS:
            data = (REPO / "wallpapers" / name).read_bytes()
            self.assertEqual(jpeg_size(data), (3840, 2160), name)

    def test_the_count_must_match_the_names(self):
        spec = {**SPEC, "wallpapers.rose.versions": 3}
        with unittest.mock.patch.object(wallpapers, "load_surface", return_value=spec):
            self.assertRaises(ValueError, wallpapers.names)


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp()) / "packages"
        wallpapers.build(cls.out)

    def test_one_package_per_wallpaper_named_from_the_spec(self):
        self.assertEqual(sorted(path.name for path in self.out.iterdir()), sorted(f"ichor-{name}" for name in wallpapers.names()))
        for wallpaper, name in wallpapers.names().items():
            metadata = json.loads((self.out / f"ichor-{wallpaper}" / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(metadata, {"KPlugin": {"Id": f"ichor-{wallpaper}", "Name": name}})

    def test_the_chart_names_survive_unescaped(self):
        raw = (self.out / "ichor-math-euler" / "metadata.json").read_text(encoding="utf-8")
        self.assertIn("Euler’s identity", raw)
        self.assertIn("Calabi–Yau", (self.out / "ichor-math-calabi-yau" / "metadata.json").read_text(encoding="utf-8"))
        self.assertIn('"Name": "Strata"', (self.out / "ichor-strata" / "metadata.json").read_text(encoding="utf-8"))

    def test_the_image_is_the_original_under_a_size_name_plasma_reads(self):
        for wallpaper in wallpapers.names():
            image = self.out / f"ichor-{wallpaper}" / "contents" / "images" / "3840x2160.jpg"
            self.assertEqual(image.read_bytes(), wallpapers.original(wallpaper).read_bytes(), wallpaper)
            self.assertFalse(image.is_symlink())
            self.assertRegex(image.stem, r"^\d+x\d+$")

    def test_a_rebuild_replaces_the_tree(self):
        out = Path(tempfile.mkdtemp()) / "packages"
        (out / "ichor-gone").mkdir(parents=True)
        wallpapers.build(out)
        self.assertFalse((out / "ichor-gone").exists())

    def test_a_missing_original_stops_the_build(self):
        originals = Path(tempfile.mkdtemp())
        with self.assertRaises(FileNotFoundError):
            wallpapers.build(Path(tempfile.mkdtemp()) / "packages", originals)


class Step(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.state = Path(tempfile.mkdtemp())

    def install(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/50-wallpapers.sh"; set -e; '
                  f'as_root() {{ "$@"; }}; WALLPAPERS_ROOT="{self.root}"; ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "ICHOR_REPO": str(REPO), "XDG_STATE_HOME": str(self.state)}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_every_package_is_placed_then_left_alone(self):
        first = self.install()
        self.assertEqual(len(re.findall(r"^  changed  wallpaper ichor-", first, re.M)), 19, first)
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), sorted(f"ichor-{name}" for name in wallpapers.names()))
        second = self.install()
        self.assertNotIn("changed", second)
        self.assertEqual(len(re.findall(r"^  ok       wallpaper ichor-", second, re.M)), 19, second)

    def test_a_drifted_package_is_restored_and_nothing_else_is_touched(self):
        self.install()
        (self.root / "other").mkdir()
        (self.root / "other" / "keep").write_text("mine")
        (self.root / "ichor-strata" / "metadata.json").write_text("{}")
        again = self.install()
        self.assertEqual(re.findall(r"^  changed  (.*)$", again, re.M), ["wallpaper ichor-strata"])
        self.assertEqual((self.root / "other" / "keep").read_text(), "mine")
        self.assertEqual(json.loads((self.root / "ichor-strata" / "metadata.json").read_text())["KPlugin"]["Name"], "Strata")


if __name__ == "__main__":
    unittest.main()
