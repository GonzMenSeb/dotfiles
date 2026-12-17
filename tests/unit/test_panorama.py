import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

from generate import panorama
from generate.chart import load_surface
from generate.panorama import Screen, canvas_rect, slice_name, slice_svg, union_svg
from tests.unit.helpers import REPO

SPEC = load_surface("monitors")
IMAGE = Path("/state/ichor/wallpaper/strata-pano.jpg")
SVG = "{http://www.w3.org/2000/svg}"
CHART = {
    "left": Screen(1, -1920, 0, 1920, 1080, 1),
    "primary": Screen(0, 0, 0, 1920, 1080, 1),
    "right": Screen(2, 1920, 0, 1080, 1920, 1),
}


def wanted(name):
    return tuple(SPEC[f"monitors.{name}.wallpaper.{key}"] for key in ("x", "width", "height"))


def document(svg):
    return ElementTree.fromstring(svg)


class CanvasRect(unittest.TestCase):
    def test_chart_three_screen_layout_gives_the_chart_crops(self):
        for name, screen in CHART.items():
            x, y, width, height = canvas_rect(screen, CHART["primary"])
            self.assertEqual((x, width, height), wanted(name), name)
            self.assertEqual(y, 0, name)

    def test_single_16_9_screen_gives_the_wallC_crop(self):
        for width, height in ((1920, 1080), (2560, 1440), (1280, 720)):
            screen = Screen(0, 0, 0, width, height, 1)
            self.assertEqual(canvas_rect(screen, screen), (1920, 0, 1920, 1080), (width, height))

    def test_portrait_primary_keeps_the_anchor(self):
        screen = Screen(0, 0, 0, 1080, 1920, 1)
        x, y, width, height = canvas_rect(screen, screen)
        self.assertEqual((y, height), (0, SPEC["monitors.primary.wallpaper.height"]))
        self.assertEqual(x + width / 2, 2880)

    def test_a_screen_above_the_primary_is_cut_above_the_canvas_top(self):
        above = Screen(1, 0, -1080, 1920, 1080, 1)
        self.assertEqual(canvas_rect(above, CHART["primary"]), (1920, -1080, 1920, 1080))


class Slice(unittest.TestCase):
    def test_scaled_primary_renders_at_physical_size(self):
        screen = Screen(0, 0, 0, 2048, 1152, 1.25)
        root = document(slice_svg(screen, screen, IMAGE))
        self.assertEqual((root.get("width"), root.get("height")), ("2560", "1440"))
        self.assertEqual(root.get("viewBox"), "1920 0 1920 1080")

    def test_the_slice_is_the_chart_wall(self):
        root = document(slice_svg(CHART["right"], CHART["primary"], IMAGE))
        self.assertEqual(root.get("viewBox"), "3840 0 1080 1920")
        self.assertEqual(root.get("preserveAspectRatio"), SPEC["monitors.wallpaper.slice_mode"])
        floor = root.find(f"{SVG}rect")
        self.assertEqual(floor.get("fill"), SPEC["monitors.wallpaper.floor_fill"])
        picture = root.find(f"{SVG}image")
        self.assertEqual(picture.get("href"), IMAGE.name)
        self.assertEqual((picture.get("width"), picture.get("height")),
                         (str(SPEC["monitors.wallpaper.image.width"]), str(SPEC["monitors.wallpaper.image.height"])))
        self.assertEqual(picture.get("preserveAspectRatio"), "none")

    def test_slice_dim_defaults_to_the_04b_output(self):
        screen = CHART["primary"]
        self.assertEqual(slice_svg(screen, screen, IMAGE, 1.0), slice_svg(screen, screen, IMAGE))
        dimmed = slice_svg(screen, screen, IMAGE, 0.6)
        image = document(dimmed).find(f"{SVG}image")
        self.assertEqual(image.get("opacity"), "0.6")
        self.assertEqual(dimmed.replace('opacity="0.6"', f'opacity="{SPEC["monitors.wallpaper.opacity"]}"'), slice_svg(screen, screen, IMAGE))

    def test_grain_follows_the_chart_recipe(self):
        root = document(slice_svg(CHART["right"], CHART["primary"], IMAGE))
        noise = root.find(f".//{SVG}feTurbulence")
        self.assertEqual((noise.get("type"), float(noise.get("baseFrequency")), int(noise.get("numOctaves")), noise.get("stitchTiles")),
                         ("fractalNoise", SPEC["monitors.grain.base_frequency"], SPEC["monitors.grain.octaves"], "stitch"))
        self.assertEqual(root.find(f".//{SVG}feColorMatrix").get("values"), SPEC["monitors.grain.color_matrix"])
        tile = root.find(f".//{SVG}pattern")
        self.assertEqual((tile.get("patternUnits"), int(tile.get("width")), int(tile.get("height"))),
                         ("userSpaceOnUse", SPEC["monitors.grain.tile_size"], SPEC["monitors.grain.tile_size"]))
        overlay = root.find(f"{SVG}g")
        self.assertEqual(overlay.get("transform"), "translate(3840 0) scale(1)")
        covered = overlay.find(f"{SVG}rect")
        self.assertEqual(float(covered.get("opacity")), SPEC["monitors.grain.opacity"])
        self.assertEqual((covered.get("width"), covered.get("height")), ("1080", "1920"))

    def test_grain_tiles_are_logical_pixels_on_a_scaled_screen(self):
        screen = Screen(0, 0, 0, 2048, 1152, 1.25)
        overlay = document(slice_svg(screen, screen, IMAGE)).find(f"{SVG}g")
        self.assertEqual(overlay.get("transform"), f"translate(1920 0) scale({1920 / 2048:.8g})")
        self.assertEqual(overlay.find(f"{SVG}rect").get("width"), "2048")


class Names(unittest.TestCase):
    def test_slice_name_changes_with_the_layout(self):
        first = slice_name(slice_svg(CHART["primary"], CHART["primary"], IMAGE))
        again = slice_name(slice_svg(CHART["primary"], CHART["primary"], IMAGE))
        moved = slice_name(slice_svg(CHART["right"], CHART["primary"], IMAGE))
        scaled = slice_name(slice_svg(Screen(0, 0, 0, 1920, 1080, 2), CHART["primary"], IMAGE))
        self.assertEqual(first, again)
        self.assertEqual(len({first, moved, scaled}), 3)
        self.assertRegex(first, r"^strata-[0-9a-f]{16}\.png$")

    def test_slice_name_changes_with_the_panorama(self):
        svg = slice_svg(CHART["primary"], CHART["primary"], IMAGE)
        before = slice_name(svg)
        with mock.patch.object(panorama, "panorama_sha", return_value="0" * 64):
            self.assertNotEqual(slice_name(svg), before)


class Union(unittest.TestCase):
    def test_every_screen_draws_its_own_grain_from_its_own_origin(self):
        root = document(union_svg(list(CHART.values()), IMAGE))
        self.assertEqual((root.get("width"), root.get("height")), ("4920", "1920"))
        nested = root.findall(f"{SVG}svg")
        self.assertEqual(len(nested), 3)
        origins = {(svg.get("x"), svg.get("y")): svg.find(f"{SVG}g").get("transform") for svg in nested}
        self.assertEqual(origins, {("0", "0"): "translate(0 0) scale(1)", ("1920", "0"): "translate(1920 0) scale(1)",
                                   ("3840", "0"): "translate(3840 0) scale(1)"})
        ids = [pattern.get("id") for pattern in root.iter(f"{SVG}pattern")]
        self.assertEqual(len(set(ids)), 3)


class Cut(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.state = self.work / "state.json"
        self.kscreen = self.work / "kscreen.json"
        self.out = self.work / "wallpaper"
        self.state.write_text(json.dumps({"screens": [
            {"index": 0, "x": 0, "y": 0, "width": 1536, "height": 864},
            {"index": 1, "x": 1536, "y": 0, "width": 1920, "height": 1080}]}))
        self.kscreen.write_text(json.dumps({"outputs": [
            {"name": "A", "connected": True, "enabled": True, "pos": {"x": 0, "y": 0}, "scale": 1.25, "size": {"width": 1920, "height": 1080}},
            {"name": "B", "connected": True, "enabled": True, "pos": {"x": 1536, "y": 0}, "scale": 1, "size": {"width": 1920, "height": 1080}},
            {"name": "C", "connected": True, "enabled": False, "pos": {"x": 1536, "y": 0}, "scale": 2, "size": {"width": 1920, "height": 1080}}]}))

    def cut(self):
        result = subprocess.run([sys.executable, "-m", "generate.panorama", "--state", self.state, "--kscreen", self.kscreen, "--out", self.out],
                                cwd=REPO, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_the_scale_comes_from_the_enabled_output_at_the_screens_position(self):
        screens = panorama.screens_of(json.loads(self.state.read_text()), json.loads(self.kscreen.read_text()))
        self.assertEqual([screen.scale for screen in screens], [1.25, 1])

    def test_a_screen_without_an_output_is_not_scaled(self):
        state = {"screens": [{"index": 0, "x": 5, "y": 5, "width": 800, "height": 600}]}
        self.assertEqual(panorama.screens_of(state, {"outputs": []})[0].scale, 1.0)

    def test_each_screen_gets_a_slice_path_and_a_pending_svg_beside_the_panorama(self):
        slices = self.cut()
        self.assertEqual(sorted(slices), ["0", "1"])
        for path in slices.values():
            self.assertEqual(Path(path).parent, self.out)
            self.assertTrue(Path(path).with_suffix(".svg").is_file())
        self.assertTrue((self.out / panorama.PANORAMA.name).is_file())

    def test_a_rendered_slice_is_not_cut_again(self):
        slices = self.cut()
        for path in slices.values():
            Path(path).write_bytes(b"png")
            Path(path).with_suffix(".svg").unlink()
        self.assertEqual(self.cut(), slices)
        self.assertEqual(sorted(path.suffix for path in self.out.iterdir()), [".jpg", ".png", ".png"])

    def test_pruning_keeps_the_used_slices_and_the_panorama(self):
        slices = self.cut()
        stale = self.out / "strata-0123456789abcdef.png"
        for path in (*slices.values(), stale):
            Path(path).write_bytes(b"png")
        listing = self.work / "slices.json"
        listing.write_text(json.dumps({"0": slices["0"]}))
        subprocess.run([sys.executable, "-m", "generate.panorama", "--out", self.out, "--prune", listing], cwd=REPO, check=True)
        self.assertEqual(sorted(path.name for path in self.out.iterdir()), sorted([panorama.PANORAMA.name, Path(slices["0"]).name]))

    def test_the_shipped_panorama_is_the_chart_asset(self):
        self.assertEqual(panorama.panorama_sha(), "5698d63222e5aff1752c7a5c253f751dabbb78318a0a7569f76674c6e192ca99")


if __name__ == "__main__":
    unittest.main()
