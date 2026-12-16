import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate.chart import js_object
from tests.unit.helpers import REPO

ICONS = REPO / "icons" / "ichor"
GLYPHS = js_object("desktop.html", "I")
APPS = js_object("desktop.html", "AP")


def inner(svg_text):
    return re.search(r"<svg[^>]*>(.*)</svg>", svg_text, re.S).group(1)


class SymbolicIcons(unittest.TestCase):
    def test_every_glyph_has_a_symbolic_svg(self):
        self.assertEqual({p.stem for p in (ICONS / "symbolic").glob("*.svg")}, set(GLYPHS))

    def test_symbolic_svgs_use_the_chart_stroke(self):
        for name in GLYPHS:
            head = re.search(r"<svg[^>]*>", (ICONS / "symbolic" / f"{name}.svg").read_text()).group()
            for attribute in ('viewBox="0 0 24 24"', 'fill="none"', 'stroke="currentColor"', 'stroke-width="1.5"',
                              'stroke-linecap="round"', 'stroke-linejoin="round"'):
                self.assertIn(attribute, head, name)

    def test_svg_paths_equal_chart_paths(self):
        for name, paths in GLYPHS.items():
            self.assertEqual(inner((ICONS / "symbolic" / f"{name}.svg").read_text()), paths, name)


class AppTiles(unittest.TestCase):
    def test_every_app_tile_exported(self):
        self.assertEqual({p.stem for p in (ICONS / "apps").glob("*.svg")}, {glyph for glyph, _ in APPS})

    def test_tile_matches_chart_geometry(self):
        tile = (ICONS / "apps" / "term.svg").read_text()
        self.assertIn('rx="11.52"', tile)
        self.assertIn('stop-color="#211d22"', tile)
        self.assertIn('stop-color="#121014"', tile)
        self.assertIn('<circle cx="38.16" cy="9.84" r="2.16" fill="#d42a35"/>', tile)
        self.assertIn(GLYPHS["term"], tile)

    def test_dolphin_uses_the_oxblood_folder_tile(self):
        self.assertEqual((ICONS / "apps" / "folder.svg").read_text(), (ICONS / "places" / "folder.svg").read_text())

    def test_folder_tile_is_oxblood_without_bead(self):
        folder = (ICONS / "places" / "folder.svg").read_text()
        self.assertIn('stop-color="#7a1520"', folder)
        self.assertIn('stop-color="#4a0b12"', folder)
        self.assertIn('stroke="#f2ebe9"', folder)
        self.assertNotIn("#d42a35", folder)


class Generator(unittest.TestCase):
    def test_icons_match_generator_output(self):
        fresh = Path(tempfile.mkdtemp())
        r = subprocess.run(["python3", "-m", "generate.icons", "--out", str(fresh)], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        committed = sorted(p.relative_to(ICONS) for p in ICONS.rglob("*.svg"))
        self.assertEqual(sorted(p.relative_to(fresh) for p in fresh.rglob("*.svg")), committed)
        for relative in committed:
            self.assertEqual((fresh / relative).read_text(), (ICONS / relative).read_text(), relative)


if __name__ == "__main__":
    unittest.main()
