import base64
import json
import math
import shlex
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from generate import bar as layout
from generate.chart import load_surface
from generate.reconcile import DUMP_SCRIPT
from generate.wallpapers import COUNT_KEYS, NAME_KEY, SIZE, package_name
from tests.vm import vm
from tests.vm.bench import first_install

ROOT = "/usr/local/share/wallpapers"
SPEC = load_surface("wallpapers")
MONITORS = load_surface("monitors")
PANORAMA = vm.REPO / "wallpapers" / "strata-pano.jpg"
GRID = 40
IMAGE_PLUGIN = "org.kde.image"
NAMES = {match[1]: value for key, value in SPEC.items() if (match := NAME_KEY.fullmatch(key))}
READ_PACKAGES = (
    "import json, pathlib; root = pathlib.Path(%r); "
    "print(json.dumps({p.name: [json.loads((p / 'metadata.json').read_text())['KPlugin']['Name'], "
    "(p / 'contents' / 'images' / %r).is_file()] for p in sorted(root.glob('ichor-*'))}))"
)


class Wallpapers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        script = shlex.quote(READ_PACKAGES % (ROOT, f"{SIZE}.jpg"))
        cls.placed = json.loads(vm.ssh(f"python3 -c {script}").stdout)

    def test_the_chart_counts_nineteen(self):
        self.assertEqual(sum(SPEC[key] for key in COUNT_KEYS), 19)
        self.assertEqual(len(NAMES), 19)

    def test_every_wallpaper_is_placed_with_its_chart_name(self):
        self.assertEqual({package: name for package, (name, _) in self.placed.items()},
                         {package_name(wallpaper): name for wallpaper, name in NAMES.items()})

    def test_every_package_carries_its_image(self):
        self.assertEqual([package for package, (_, image) in self.placed.items() if not image], [])


def gray_blocks(source, columns, rows, stretch=None):
    command = ["convert", str(source), *(["-resize", f"{stretch[0]}x{stretch[1]}!"] if stretch else []), "-alpha", "off",
               "-scale", f"{columns}x{rows}!", "-colorspace", "Gray", "-depth", "8", "gray:-"]
    data = subprocess.run(command, capture_output=True, check=True).stdout
    return [list(data[row * columns:(row + 1) * columns]) for row in range(rows)]


def gray_of(colour):
    return subprocess.run(["convert", f"xc:{colour}", "-colorspace", "Gray", "-depth", "8", "gray:-"], capture_output=True, check=True).stdout[0]


def pixel_size(source):
    width, height = subprocess.run(["convert", str(source), "-format", "%w %h", "info:"], capture_output=True, check=True, text=True).stdout.split()
    return int(width), int(height)


def window(blocks, column, row, columns, rows):
    return [line[column:column + columns] for line in blocks[row:row + rows]]


def mean(blocks):
    flat = [value for line in blocks for value in line]
    return sum(flat) / len(flat)


def residual(a, b):
    mean_a, mean_b = mean(a), mean(b)
    pairs = [(x, y) for line_a, line_b in zip(a, b) for x, y in zip(line_a, line_b)]
    return sum(abs((x - mean_a) - (y - mean_b)) for x, y in pairs) / len(pairs)


def pulled(path):
    target = Path(tempfile.mkdtemp()) / Path(path).name
    target.write_bytes(base64.b64decode(vm.ssh(f"base64 -w0 {shlex.quote(path)}").stdout))
    return target


class Panorama(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        state = json.loads(vm.plasma_eval(DUMP_SCRIPT))
        cls.outputs = vm.outputs()
        cls.primary = next(output for output in cls.outputs if output["primary"])
        cls.screens = {screen["index"]: (screen["x"], screen["y"]) for screen in state["screens"]}
        cls.panels = state["panels"]
        desktops = {desktop["screen"]: desktop for desktop in state["desktops"]}
        found = {origin: desktops[index] for index, origin in cls.screens.items()}
        cls.desktops = {output["name"]: found[(output["x"], output["y"])] for output in cls.outputs}
        cls.paths = {name: urllib.parse.unquote(urllib.parse.urlparse(desktop["image"]).path) for name, desktop in cls.desktops.items()}
        cls.canvas = (MONITORS["monitors.wallpaper.image.width"], MONITORS["monitors.wallpaper.image.height"])
        cls.panorama = gray_blocks(PANORAMA, cls.canvas[0] // GRID, cls.canvas[1] // GRID, cls.canvas)

    def rect(self, output):
        low, high = (int(edge) for edge in MONITORS["monitors.wallpaper.center_monitor_x_range"].split(".."))
        factor = MONITORS["monitors.primary.wallpaper.height"] / self.primary["height"]
        left = (low + high) / 2 - self.primary["width"] * factor / 2 + (output["x"] - self.primary["x"]) * factor
        return left, (output["y"] - self.primary["y"]) * factor, output["width"] * factor, output["height"] * factor

    def test_the_primary_is_cut_where_the_chart_cuts_it(self):
        wanted = (MONITORS["monitors.primary.wallpaper.x"], 0, MONITORS["monitors.primary.wallpaper.width"],
                  MONITORS["monitors.primary.wallpaper.height"])
        self.assertEqual(self.rect(self.primary), wanted)

    def test_every_output_has_its_own_slice_in_the_image_plugin(self):
        self.assertEqual(len(set(self.paths.values())), len(self.outputs))
        for name, desktop in self.desktops.items():
            self.assertEqual(desktop["wallpaperPlugin"], IMAGE_PLUGIN, name)
            self.assertEqual(vm.ssh(f"test -f {shlex.quote(self.paths[name])}", check=False).returncode, 0, self.paths[name])

    def test_each_slice_is_the_panorama_cut_at_the_layouts_offset(self):
        compared = 0
        for output in self.outputs:
            left, top, width, height = self.rect(output)
            if left < 0 or top < 0 or left + width > self.canvas[0] or top + height > self.canvas[1]:
                continue
            slice_file = pulled(self.paths[output["name"]])
            pixels = pixel_size(slice_file)
            self.assertEqual(pixels[0] * output["height"], pixels[1] * output["width"], f"{output['name']} {pixels}")
            columns, rows = round(width / GRID), round(height / GRID)
            seen = gray_blocks(slice_file, columns, rows)
            column, row = round(left / GRID), round(top / GRID)
            candidates = range(len(self.panorama[0]) - columns + 1)
            costs = {at: residual(seen, window(self.panorama, at, row, columns, rows)) for at in candidates}
            self.assertEqual(min(costs, key=costs.get), column, f"{output['name']}: cost at {column} is {costs[column]:.2f}")
            compared += 1
        self.assertGreater(compared, 0)

    def test_grain_only_lightens_and_never_past_its_opacity(self):
        ceiling = math.ceil(MONITORS["monitors.grain.opacity"] * 255)
        for output in self.outputs:
            left, top, width, height = self.rect(output)
            columns, rows = round(width / GRID), round(height / GRID)
            seen = mean(gray_blocks(pulled(self.paths[output["name"]]), columns, rows))
            outside = left >= self.canvas[0] or left + width <= 0 or top >= self.canvas[1] or top + height <= 0
            if outside:
                base = gray_of(MONITORS["monitors.wallpaper.floor_fill"])
            elif left < 0 or top < 0 or left + width > self.canvas[0] or top + height > self.canvas[1]:
                continue
            else:
                base = mean(window(self.panorama, round(left / GRID), round(top / GRID), columns, rows))
            self.assertGreater(seen, base, output["name"])
            self.assertLessEqual(seen - base, ceiling, output["name"])

    def test_every_output_has_a_bar_of_the_charts_height_and_only_the_primary_carries_the_tray(self):
        self.assertEqual(len(self.panels), len(self.outputs))
        carriers = []
        for panel in self.panels:
            self.assertEqual((panel["location"], panel["height"]), ("top", MONITORS["monitors.bar.height"]), panel["id"])
            if any(widget["type"] == layout.TRAY for widget in panel["widgets"]):
                carriers.append(self.screens[panel["screen"]])
        self.assertEqual(carriers, [(self.primary["x"], self.primary["y"])])


if __name__ == "__main__":
    unittest.main()
