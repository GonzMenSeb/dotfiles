import hashlib
import json
import re
import struct
import subprocess
import unittest

from generate.surfaces import value_grounded
from tests.unit.helpers import REPO

TOKENS = REPO / "spec" / "tokens.json"


class Chart(unittest.TestCase):
    def test_chart_is_pinned(self):
        r = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=REPO / "chart", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Tokens(unittest.TestCase):
    def setUp(self):
        self.tokens = json.loads(TOKENS.read_text())

    def test_palette_has_24_tokens_from_chart(self):
        palette = self.tokens["palette"]
        self.assertEqual(len(palette), 24)
        self.assertEqual(palette["art"], "#d42a35")
        self.assertEqual(palette["void"], "#0b0a0c")
        self.assertEqual(palette["label"], "#6e6469")

    def test_ansi_has_16_hex(self):
        ansi = self.tokens["ansi"]
        self.assertEqual(len(ansi), 16)
        self.assertEqual(ansi[0], "#121014")
        self.assertEqual(ansi[4], "#6f7fa8")
        self.assertEqual(ansi[15], "#f2ebe9")

    def test_icon_sets_listed(self):
        self.assertEqual(len(self.tokens["icons"]["symbolic"]), 60)
        self.assertEqual(self.tokens["icons"]["apps"][0], ["term", "Ghostty"])

    def test_tokens_match_generator_output(self):
        fresh = subprocess.run(["python3", "-m", "generate.tokens", "--print"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        self.assertEqual(fresh.stdout, TOKENS.read_text())


SURFACES = REPO / "spec" / "surfaces"
CHART_PAGES = ("desktop.html", "terminal.html", "apps.html")


def surface_files():
    return sorted(SURFACES.glob("*.json"))


def grounded(item):
    lines = (REPO / "chart" / item["file"]).read_text().splitlines()
    window = lines[max(0, item["line"] - 4):item["line"] + 3]
    return any(item["snippet"] in line for line in window)


class Surfaces(unittest.TestCase):
    def test_every_section_has_a_surface_file(self):
        sections = {"wallpapers"}
        for page in CHART_PAGES:
            sections |= set(re.findall(r'class="band" id="([a-z-]+)"', (REPO / "chart" / page).read_text()))
        self.assertEqual({path.stem for path in surface_files()}, sections)

    def test_every_surface_entry_is_grounded(self):
        problems = []
        for path in surface_files():
            surface = json.loads(path.read_text())
            for item in surface["entries"] + surface["behaviours"] + surface.get("derived", []):
                if not grounded(item):
                    problems.append(f"{path.stem}: {item.get('key', item.get('text'))!r} not at {item['file']}:{item['line']}")
            for entry in surface["entries"]:
                if not value_grounded(entry):
                    problems.append(f"{path.stem}: {entry['key']}={entry['value']!r} not in {entry['snippet']!r}")
        self.assertEqual(problems, [], "\n".join(problems[:40]))


PANORAMA = REPO / "wallpapers" / "strata-pano.jpg"
PANORAMA_SHA256 = "5698d63222e5aff1752c7a5c253f751dabbb78318a0a7569f76674c6e192ca99"


def jpeg_size(data):
    position = 2
    while position < len(data):
        marker, length = struct.unpack(">xBH", data[position:position + 4])
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[position + 5:position + 9])
            return width, height
        position += 2 + length
    raise ValueError("no frame header")


class Panorama(unittest.TestCase):
    def test_panorama_asset_is_pinned(self):
        data = PANORAMA.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), PANORAMA_SHA256)
        self.assertEqual(jpeg_size(data), (4320, 1440))

    def test_every_conflict_has_a_ruling_when_a_plan_depends_on_it(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        for topic in ("panorama size", "vitals copper threshold"):
            self.assertIn("ruling", conflicts[topic], topic)


class LoadSurface(unittest.TestCase):
    def test_pager_desktops_are_counted_from_the_chart(self):
        from generate.chart import load_surface
        self.assertEqual(load_surface("bar")["bar.pager.desktops"], 4)

    def test_grain_colour_matrix_is_the_chart_s(self):
        from generate.chart import load_surface
        self.assertEqual(load_surface("monitors")["monitors.grain.color_matrix"], "0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 1 0")

    def test_load_surface_returns_values_by_key(self):
        from generate.chart import load_surface
        bar = load_surface("bar")
        self.assertEqual(bar["bar.height"], 30)
        surface = json.loads((SURFACES / "bar.json").read_text())
        self.assertEqual(set(bar), {entry["key"] for entry in surface["entries"]})


if __name__ == "__main__":
    unittest.main()
